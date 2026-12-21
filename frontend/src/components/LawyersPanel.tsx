import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Scale } from 'lucide-react';
import api from '../api';
import { RoleEnum, UserRead } from '../types';

export const LawyersPanel: React.FC = () => {
  const [lawyers, setLawyers] = useState<UserRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actioningId, setActioningId] = useState<number | null>(null);
  const fetchLawyers = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<UserRead[]>('/users/', { params: { role: RoleEnum.lawyer } });
      setLawyers(response.data); setError(null);
    } catch { setError('Failed to load lawyer accounts.'); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { fetchLawyers(); }, [fetchLawyers]);
  const updateLawyer = async (id: number, body: Record<string, unknown>) => {
    setActioningId(id);
    try { await api.patch(`/users/${id}`, body); await fetchLawyers(); }
    catch { setError('Update failed. Confirm the Bar enrollment details and try again.'); }
    finally { setActioningId(null); }
  };

  return <div className="max-w-4xl mx-auto">
    <h1 className="text-2xl font-black text-[#0A0A0A] mb-1">Lawyer Accounts</h1>
    <p className="text-gray-500 text-sm mb-2">Review professional profiles and verify Bar enrollment before publishing a lawyer.</p>
    <p className="text-xs text-amber-800 bg-amber-50 border border-amber-100 rounded-lg p-3 mb-6">A submitted enrollment number is not proof of good standing. Confirm it against official Nigerian Bar records before verification.</p>
    {error && <div role="alert" className="mb-4 bg-red-50 text-red-600 p-3 rounded-lg text-sm"><AlertCircle size={16} className="inline mr-2" />{error}</div>}
    {loading ? <div className="py-16 text-center text-gray-500">Loading lawyer accounts...</div> : lawyers.length === 0 ? <div className="bg-white p-12 rounded-2xl text-center border border-gray-100"><Scale size={40} className="text-gray-300 mx-auto mb-3" /><p className="text-gray-500">No lawyer accounts registered yet.</p></div> : <div className="space-y-3">
      {lawyers.map((lawyer) => {
        const busy = actioningId === lawyer.id;
        return <article key={lawyer.id} className="bg-white rounded-2xl border border-gray-100 p-4 flex flex-col sm:flex-row sm:items-center gap-4">
          <div className="w-11 h-11 rounded-full bg-[#0A0A0A] flex items-center justify-center shrink-0"><Scale size={18} className="text-[#C9A84C]" /></div>
          <div className="flex-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2"><p className="font-bold text-[#0A0A0A]">{lawyer.name}</p>{lawyer.is_verified && <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-[#FBF5E6] text-[#b8963e]">Verified</span>}{!lawyer.is_active && <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-700">Suspended</span>}</div>
            <p className="text-sm text-gray-500 mt-1">{lawyer.email} · {lawyer.phone}</p>
            <p className="text-xs text-gray-600 mt-1">Bar enrollment: <strong>{lawyer.bar_enrollment_number || 'Not supplied'}</strong>{lawyer.years_of_experience != null ? ` · ${lawyer.years_of_experience} years experience` : ''}</p>
            {lawyer.specializations?.length ? <p className="text-xs text-gray-500 mt-1">{lawyer.specializations.join(' · ')}</p> : null}
            {lawyer.bio && <p className="text-xs text-gray-500 mt-1 line-clamp-2">{lawyer.bio}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button disabled={busy || (!lawyer.is_verified && !lawyer.bar_enrollment_number)} title={!lawyer.bar_enrollment_number ? 'Enrollment number required' : 'Verify after external record check'} onClick={() => updateLawyer(lawyer.id, { is_verified: !lawyer.is_verified })} className="text-xs font-bold px-3 py-2 rounded-lg bg-[#C9A84C] text-black disabled:opacity-40">{lawyer.is_verified ? 'Unverify' : 'Verify'}</button>
            <button disabled={busy} onClick={() => updateLawyer(lawyer.id, { is_active: !lawyer.is_active })} className={`text-xs font-bold px-3 py-2 rounded-lg disabled:opacity-50 ${lawyer.is_active ? 'bg-red-50 text-red-700' : 'bg-emerald-50 text-emerald-700'}`}>{lawyer.is_active ? 'Suspend' : 'Reactivate'}</button>
          </div>
        </article>;
      })}
    </div>}
  </div>;
};
