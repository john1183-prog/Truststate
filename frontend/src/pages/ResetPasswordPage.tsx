import React, { FormEvent, useState } from 'react';
import axios from 'axios';
import { Link, useSearchParams } from 'react-router-dom';
import api from '../api';
import { Lock, ArrowLeft } from 'lucide-react';

export const ResetPasswordPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    setError('');
    setMessage('');
    if (!token) {
      setError('This password reset link is invalid or incomplete.');
      return;
    }
    if (password.length < 8) {
      setError('Your new password must contain at least 8 characters.');
      return;
    }
    if (password !== confirmation) {
      setError('The passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const response = await api.post('/auth/password-reset/confirm', {
        token,
        new_password: password,
      });
      setMessage(response.data.message || 'Password updated. Please sign in again.');
      setPassword('');
      setConfirmation('');
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response?.status === 429) {
        setError('Too many attempts. Please wait before trying again.');
      } else if (axios.isAxiosError(err) && err.response?.status === 400) {
        setError('This password reset link is invalid or expired. Request a new link.');
      } else {
        setError('We could not reset your password. Please try again later.');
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
          <h1 className="mt-1 text-2xl font-black text-[#0A0A0A]">Choose a new password</h1>
          <p className="mt-2 text-sm text-gray-500">Your reset link can only be used once and expires after 30 minutes.</p>
        </div>

        {message && <div role="status" className="mb-4 rounded-xl border border-green-100 bg-green-50 p-3 text-sm text-green-800">{message}</div>}
        {error && <div role="alert" className="mb-4 rounded-xl border border-red-100 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="new-password" className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-gray-700">New password</label>
            <input id="new-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} className="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm text-[#0A0A0A] outline-none focus:border-[#C9A84C] focus:ring-2 focus:ring-[#C9A84C]" />
          </div>
          <div>
            <label htmlFor="confirm-password" className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-gray-700">Confirm password</label>
            <input id="confirm-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={confirmation} onChange={(event) => setConfirmation(event.target.value)} className="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm text-[#0A0A0A] outline-none focus:border-[#C9A84C] focus:ring-2 focus:ring-[#C9A84C]" />
          </div>
          <button type="submit" disabled={submitting || !token} className="w-full rounded-xl bg-[#C9A84C] px-6 py-3.5 text-sm font-black text-black transition-colors hover:bg-[#b8963e] disabled:opacity-60">
            {submitting ? 'Updating…' : 'Update password'}
          </button>
        </form>
        <Link to="/login" className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-gray-500 hover:text-[#0A0A0A]">
          <ArrowLeft size={15} /> Back to sign in
        </Link>
      </div>
    </div>
  );
};

export default ResetPasswordPage;
