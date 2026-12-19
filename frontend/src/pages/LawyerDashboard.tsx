import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle, Clock, Scale, XCircle } from 'lucide-react';
import api from '../api';
import { LegalRequestRead, LegalRequestStatusEnum, NotificationRead } from '../types';
import { useAuth } from '../auth/AuthContext';
import { useNotificationPolling } from '../hooks/useNotificationPolling';

type Filter = 'all' | LegalRequestStatusEnum;
const filters: { label: string; value: Filter }[] = [
  { label: 'All', value: 'all' }, { label: 'Pending', value: LegalRequestStatusEnum.pending },
  { label: 'Contacted', value: LegalRequestStatusEnum.contacted }, { label: 'Completed', value: LegalRequestStatusEnum.completed },
  { label: 'Cancelled', value: LegalRequestStatusEnum.cancelled },
];
const styles: Record<string, string> = {
  pending: 'bg-amber-100 text-amber-800', contacted: 'bg-purple-100 text-purple-800',
  completed: 'bg-emerald-100 text-emerald-800', cancelled: 'bg-red-100 text-red-700',
};

export const LawyerDashboard: React.FC = () => {
  const { user } = useAuth();
  const { unreadCount, refreshUnreadCount } = useNotificationPolling();
  const [showNotifications, setShowNotifications] = useState(false);
  const [notifications, setNotifications] = useState<NotificationRead[]>([]);
  const [requests, setRequests] = useState<LegalRequestRead[]>([]);
  const [filter, setFilter] = useState<Filter>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actioningId, setActioningId] = useState<number | null>(null);

  const fetchRequests = useCallback(async () => {
    if (!user?.is_verified) { setRequests([]); setLoading(false); return; }
    setLoading(true);
    try {
      const params = filter === 'all' ? {} : { status: filter };
      const response = await api.get<LegalRequestRead[]>('/lawyer/legal-requests/', { params });
      setRequests(response.data); setError(null);
    } catch { setError('We could not load your assigned requests. Refresh and try again.'); }
    finally { setLoading(false); }
  }, [filter, user?.is_verified]);
  useEffect(() => { fetchRequests(); }, [fetchRequests]);

  const openNotifications = async () => {
    setShowNotifications(true);
    try {
      const response = await api.get<NotificationRead[]>('/notifications/', { params: { limit: 30 } });
      setNotifications(response.data);
    } catch { setError('Could not load notifications.'); }
  };

  const markNotificationRead = async (id: number) => {
    try {
      await api.patch(`/notifications/${id}/read`);
      setNotifications((current) => current.map((item) => item.id === id ? { ...item, is_read: true } : item));
      await refreshUnreadCount();
    } catch { setError('Could not update that notification.'); }
  };

  const updateStatus = async (id: number, status: LegalRequestStatusEnum) => {
    setActioningId(id); setError(null);
    try { await api.patch(`/lawyer/legal-requests/${id}`, { status }); await fetchRequests(); }
    catch { setError('That update could not be saved. Please try again.'); }
    finally { setActioningId(null); }
  };

  return <div className="flex-1 bg-[#F8F6F1] min-h-full"><div className="max-w-6xl mx-auto px-4 py-8 sm:py-10">
    <div className="flex flex-wrap items-start justify-between gap-4 mb-7">
      <div><p className="text-xs font-black uppercase tracking-widest text-[#C9A84C]">Legal workspace</p><h1 className="text-2xl sm:text-3xl font-black text-[#0A0A0A] mt-1">Welcome, {user?.name}</h1><p className="text-sm text-gray-500 mt-1">Manage client inquiries assigned to your verified profile.</p></div>
      <button onClick={showNotifications ? () => setShowNotifications(false) : openNotifications} className="bg-white border border-gray-200 rounded-xl px-4 py-3 text-sm font-bold text-[#0A0A0A] hover:border-[#C9A84C]">{showNotifications ? 'Back to requests' : `Notifications (${unreadCount})`}</button>
    </div>
    {!user?.is_verified ? <section className="bg-white border border-amber-100 rounded-2xl p-6 sm:p-8">
      <h2 className="text-lg font-black text-[#0A0A0A]">Professional verification pending</h2>
      <p className="text-sm text-gray-600 mt-2 leading-relaxed">Your account has been created, but the Trust Estate team must confirm your Nigerian Bar enrollment details before your profile is published or legal requests can be assigned to you. You can sign in again later to check your workspace.</p>
    </section> : showNotifications ? <section className="bg-white border border-gray-100 rounded-2xl p-4 sm:p-6">
      <h2 className="font-black text-[#0A0A0A] mb-4">Notifications</h2>
      {notifications.length === 0 ? <p className="py-12 text-center text-sm text-gray-500">No notifications yet.</p> : <div className="space-y-2">{notifications.map((item) => <article key={item.id} className={`rounded-xl border p-4 ${item.is_read ? 'border-gray-100 bg-white' : 'border-[#C9A84C]/40 bg-[#FBF5E6]/40'}`}><div className="flex items-start justify-between gap-3"><div><p className="font-bold text-sm text-[#0A0A0A]">{item.title}</p><p className="text-sm text-gray-600 mt-1">{item.message}</p><p className="text-xs text-gray-400 mt-2">{new Date(item.created_at).toLocaleString('en-NG')}</p></div>{!item.is_read && <button onClick={() => markNotificationRead(item.id)} className="text-xs font-bold text-[#8A6A1D] shrink-0">Mark read</button>}</div></article>)}</div>}
    </section> : <section className="bg-white border border-gray-100 rounded-2xl p-4 sm:p-6">
      <div className="flex items-center gap-2 mb-4"><Scale size={19} className="text-[#C9A84C]" /><h2 className="font-black text-[#0A0A0A]">Assigned legal requests</h2></div>
      <div className="flex flex-wrap gap-2 mb-6">{filters.map((item) => <button key={item.value} onClick={() => setFilter(item.value)} className={`px-3 py-2 rounded-lg text-xs font-bold ${filter === item.value ? 'bg-[#0A0A0A] text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}>{item.label}</button>)}</div>
      {error && <div role="alert" className="mb-4 bg-red-50 text-red-700 p-3 rounded-xl text-sm flex gap-2"><AlertCircle size={16} />{error}</div>}
      {loading ? <div className="py-16 text-center text-gray-500">Loading assigned requests...</div> : requests.length === 0 ? <div className="py-16 text-center"><Scale size={38} className="text-gray-300 mx-auto mb-3" /><p className="font-bold text-gray-700">No requests in this view</p><p className="text-sm text-gray-400 mt-1">New assignments will appear here.</p></div> : <div className="space-y-3">
        {requests.map((request) => {
          const busy = actioningId === request.id;
          return <article key={request.id} className="border border-gray-100 rounded-xl p-4 sm:p-5">
            <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-black text-[#0A0A0A]">{request.service_type}</p><p className="text-sm text-gray-500 mt-1">{request.name} · {request.phone}{request.email ? ` · ${request.email}` : ''}</p></div><span className={`text-xs font-bold px-2.5 py-1 rounded-full capitalize ${styles[request.status]}`}>{request.status}</span></div>
            {request.message && <p className="text-sm text-gray-600 bg-gray-50 border border-gray-100 rounded-lg p-3 mt-3">{request.message}</p>}
            <div className="flex flex-wrap items-center justify-between gap-3 mt-4"><span className="text-xs text-gray-400 flex items-center gap-1"><Clock size={13} />{new Date(request.created_at).toLocaleString('en-NG')}</span><div className="flex flex-wrap gap-2">
              {request.status === LegalRequestStatusEnum.pending && <><button disabled={busy} onClick={() => updateStatus(request.id, LegalRequestStatusEnum.contacted)} className="text-xs font-bold px-3 py-2 rounded-lg bg-purple-600 text-white disabled:opacity-50"><CheckCircle size={13} className="inline mr-1" />Mark Contacted</button><button disabled={busy} onClick={() => updateStatus(request.id, LegalRequestStatusEnum.cancelled)} className="text-xs font-bold px-3 py-2 rounded-lg bg-red-50 text-red-700 disabled:opacity-50"><XCircle size={13} className="inline mr-1" />Cancel</button></>}
              {request.status === LegalRequestStatusEnum.contacted && <><button disabled={busy} onClick={() => updateStatus(request.id, LegalRequestStatusEnum.completed)} className="text-xs font-bold px-3 py-2 rounded-lg bg-emerald-600 text-white disabled:opacity-50"><CheckCircle size={13} className="inline mr-1" />Complete</button><button disabled={busy} onClick={() => updateStatus(request.id, LegalRequestStatusEnum.cancelled)} className="text-xs font-bold px-3 py-2 rounded-lg bg-red-50 text-red-700 disabled:opacity-50">Cancel</button></>}
            </div></div>
          </article>;
        })}
      </div>}
    </section>}
  </div></div>;
};
