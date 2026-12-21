import React, { FormEvent, useState } from 'react';
import axios from 'axios';
import { Link } from 'react-router-dom';
import api from '../api';
import { Lock, ArrowLeft } from 'lucide-react';

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setMessage('');
    setError('');
    try {
      const response = await api.post('/auth/password-reset/request', { email: email.trim() });
      setMessage(response.data.message || 'If an active account exists for that email, a reset link will be sent.');
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response?.status === 429) {
        setError('Too many requests. Please wait before trying again.');
      } else if (axios.isAxiosError(err) && err.response?.status === 503) {
        setError('Password recovery is temporarily unavailable. Please contact Trust Estate support.');
      } else {
        setError('We could not process that request. Please try again later.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center bg-[#F8F6F1] px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-gray-100 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#0A0A0A] text-[#C9A84C]">
            <Lock size={25} />
          </div>
          <p className="text-xs font-black uppercase tracking-widest text-[#C9A84C]">Account recovery</p>
          <h1 className="mt-1 text-2xl font-black text-[#0A0A0A]">Forgot your password?</h1>
          <p className="mt-2 text-sm text-gray-500">Enter the email address associated with your account.</p>
        </div>

        {message && <div role="status" className="mb-4 rounded-xl border border-green-100 bg-green-50 p-3 text-sm text-green-800">{message}</div>}
        {error && <div role="alert" className="mb-4 rounded-xl border border-red-100 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

        <form onSubmit={submit} className="space-y-4">
          <label className="block text-xs font-bold uppercase tracking-wider text-gray-700" htmlFor="recovery-email">Email address</label>
          <input
            id="recovery-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm text-[#0A0A0A] outline-none focus:border-[#C9A84C] focus:ring-2 focus:ring-[#C9A84C]"
            placeholder="you@example.com"
          />
          <button type="submit" disabled={submitting} className="w-full rounded-xl bg-[#C9A84C] px-6 py-3.5 text-sm font-black text-black transition-colors hover:bg-[#b8963e] disabled:opacity-60">
            {submitting ? 'Sending…' : 'Send reset link'}
          </button>
        </form>
        <Link to="/login" className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-gray-500 hover:text-[#0A0A0A]">
          <ArrowLeft size={15} /> Back to sign in
        </Link>
      </div>
    </div>
  );
};

export default ForgotPasswordPage;
