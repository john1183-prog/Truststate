import React, { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle, UserPlus } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { RoleEnum, UserRegister } from '../types';

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState<UserRegister>({ name: '', email: '', phone: '', password: '', role: RoleEnum.agent });
  const [specializations, setSpecializations] = useState('');
  const [bio, setBio] = useState('');
  const [experience, setExperience] = useState('');
  const [barNumber, setBarNumber] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState(false);
  const input = 'w-full min-h-11 px-4 py-3 border border-gray-200 rounded-xl text-sm focus:ring-2 focus:ring-[#C9A84C] outline-none';
  const label = 'block text-xs font-bold text-gray-700 uppercase tracking-wider mb-1.5';
  const change = (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: name === 'role' ? value as RoleEnum : value }));
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setLoading(true); setError(null);
    try {
      const payload: UserRegister = { ...form, ...(form.role === RoleEnum.lawyer ? {
        specializations: specializations.split(',').map((item) => item.trim()).filter(Boolean),
        bio: bio.trim() || undefined, years_of_experience: experience ? Number(experience) : undefined,
        bar_enrollment_number: barNumber.trim(),
      } : {}) };
      await register(payload); setCreated(true);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail || 'We could not create your account. Check your details and try again.');
    } finally { setLoading(false); }
  };

  return <div className="flex-1 flex items-center justify-center py-12 px-4 bg-gradient-to-br from-[#F8F6F1] via-[#F5F1E7] to-[#EEE9DC]">
    <div className="w-full max-w-xl bg-white rounded-[1.75rem] border border-white p-7 sm:p-9 shadow-[0_24px_80px_rgba(16,17,20,0.11)]">
      {created ? <div className="text-center py-6">
        <CheckCircle size={48} className="text-emerald-600 mx-auto mb-4" />
        <h1 className="text-2xl font-black text-[#0A0A0A]">Application received</h1>
        <p className="text-sm text-gray-600 mt-3">{form.role === RoleEnum.lawyer ? 'Your lawyer profile is pending administrator verification and appears publicly only after approval.' : 'Your agent account is ready. New listings start pending review and are not public until approved.'}</p>
        <button onClick={() => navigate('/login')} className="mt-6 w-full bg-[#C9A84C] text-black font-black py-3 rounded-xl">Continue to Sign In</button>
      </div> : <>
        <div className="text-center mb-6">
          <div className="w-14 h-14 mx-auto mb-4 rounded-2xl bg-[#0A0A0A] text-[#C9A84C] flex items-center justify-center"><UserPlus size={26} /></div>
          <p className="text-xs font-black uppercase tracking-widest text-[#C9A84C]">Trust Estate Network</p>
          <h1 className="text-2xl font-black text-[#0A0A0A] mt-1">Create a professional account</h1>
          <p className="text-sm text-gray-500 mt-2">Join as a property agent or legal professional.</p>
        </div>
        {error && <div role="alert" className="mb-4 bg-red-50 text-red-700 p-3 rounded-xl text-sm flex gap-2"><AlertCircle size={17} />{error}</div>}
        <form onSubmit={submit} className="space-y-4">
          <div><label className={label} htmlFor="role">Account type</label><select id="role" name="role" value={form.role} onChange={change} className={`${input} bg-white`}><option value={RoleEnum.agent}>Property Agent</option><option value={RoleEnum.lawyer}>Legal Professional</option></select></div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div><label className={label} htmlFor="name">Full name</label><input id="name" name="name" required value={form.name} onChange={change} className={input} autoComplete="name" /></div>
            <div><label className={label} htmlFor="phone">Phone number</label><input id="phone" name="phone" required value={form.phone} onChange={change} className={input} autoComplete="tel" /></div>
          </div>
          <div><label className={label} htmlFor="email">Email address</label><input id="email" name="email" type="email" required value={form.email} onChange={change} className={input} autoComplete="email" /></div>
          <div><label className={label} htmlFor="password">Password</label><input id="password" name="password" type="password" required minLength={8} maxLength={128} value={form.password} onChange={change} className={input} autoComplete="new-password" /></div>
          {form.role === RoleEnum.lawyer && <div className="space-y-4 border-t border-gray-100 pt-4">
            <p className="text-sm font-bold text-[#0A0A0A]">Professional profile</p>
            <div><label className={label} htmlFor="specializations">Specializations</label><input id="specializations" value={specializations} onChange={(e) => setSpecializations(e.target.value)} className={input} placeholder="Property law, conveyancing, land registration" /><p className="text-xs text-gray-400 mt-1">Separate areas of practice with commas.</p></div>
            <div><label className={label} htmlFor="bar-number">Nigerian Bar enrollment number</label><input id="bar-number" required maxLength={80} value={barNumber} onChange={(e) => setBarNumber(e.target.value)} className={input} autoComplete="off" /><p className="text-xs text-gray-400 mt-1">Used only by administrators to review your application. It is not shown on your public profile.</p></div>
            <div><label className={label} htmlFor="experience">Years of experience</label><input id="experience" type="number" min="0" max="70" value={experience} onChange={(e) => setExperience(e.target.value)} className={input} /></div>
            <div><label className={label} htmlFor="bio">Professional biography</label><textarea id="bio" value={bio} onChange={(e) => setBio(e.target.value)} rows={3} maxLength={1200} className={input} placeholder="Briefly describe your property law experience." /></div>
          </div>}
          <button type="submit" disabled={loading} className="w-full min-h-12 bg-[#C9A84C] hover:bg-[#D8B85F] disabled:opacity-60 text-[#17130A] font-extrabold rounded-xl transition-all hover:-translate-y-0.5 hover:shadow-lg">{loading ? 'Creating account...' : 'Create Account'}</button>
        </form>
        <p className="text-center text-sm text-gray-500 mt-5">Already registered? <Link to="/login" className="font-bold text-[#0A0A0A] hover:text-[#b8963e]">Sign in</Link></p>
      </>}
    </div>
  </div>;
};
