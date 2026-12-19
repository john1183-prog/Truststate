import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CalendarDays, CheckCircle, Clock, Phone, XCircle } from 'lucide-react';
import api from '../api';
import { InspectionRequestRead, InspectionStatusEnum } from '../types';

const statusStyles: Record<string, string> = {
  pending: 'bg-amber-100 text-amber-800', confirmed: 'bg-purple-100 text-purple-800',
  completed: 'bg-emerald-100 text-emerald-800', cancelled: 'bg-red-100 text-red-700',
};

export const AgentInspectionsPanel: React.FC = () => {
  const [requests, setRequests] = useState<InspectionRequestRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actioningId, setActioningId] = useState<number | null>(null);
  const fetchRequests = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<InspectionRequestRead[]>('/agent/inspections/');
      setRequests(response.data); setError(null);
    } catch { setError('Could not load viewing requests. Please refresh.'); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { fetchRequests(); }, [fetchRequests]);

  const updateStatus = async (id: number, status: InspectionStatusEnum) => {
    setActioningId(id); setError(null);
    try { await api.patch(`/inspections/${id}`, { status }); await fetchRequests(); }
    catch { setError('That status change is not available. Refresh the request and try again.'); }
    finally { setActioningId(null); }
  };

  return <div className="max-w-5xl mx-auto">
    <div className="mb-6"><h1 className="text-2xl font-black text-[#0A0A0A]">Viewing Requests</h1><p className="text-sm text-gray-500 mt-1">Respond to inspection enquiries for your properties.</p></div>
    {error && <div role="alert" className="mb-4 bg-red-50 text-red-700 p-3 rounded-xl text-sm flex gap-2"><AlertCircle size={16} />{error}</div>}
    {loading ? <div className="py-16 text-center text-gray-500">Loading viewing requests...</div> : requests.length === 0 ? <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center"><CalendarDays size={40} className="text-gray-300 mx-auto mb-3" /><p className="font-bold text-gray-700">No viewing requests yet</p><p className="text-sm text-gray-400 mt-1">New enquiries for your approved properties will appear here.</p></div> : <div className="space-y-3">
      {requests.map((request) => {
        const busy = actioningId === request.id;
        return <article key={request.id} className="bg-white rounded-2xl border border-gray-100 p-4 sm:p-5">
          <div className="flex flex-wrap justify-between items-start gap-3"><div><h2 className="font-black text-[#0A0A0A]">{request.property.title}</h2><p className="text-xs text-gray-400 mt-1">{request.property.neighborhood}</p></div><span className={`px-2.5 py-1 rounded-full text-xs font-bold capitalize ${statusStyles[request.status]}`}>{request.status}</span></div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4 text-sm">
            <div><p className="font-bold text-gray-800">{request.name}</p><a href={`tel:${request.phone}`} className="text-[#8A6A1D] text-xs font-semibold inline-flex items-center gap-1 mt-1"><Phone size={12} />{request.phone}</a>{request.email && <p className="text-xs text-gray-500 mt-1">{request.email}</p>}</div>
            <div className="bg-gray-50 rounded-lg p-3"><p className="text-[10px] uppercase tracking-wider font-bold text-gray-400">Preferred viewing time</p><p className="text-sm font-semibold text-gray-700 mt-1 flex items-start gap-1.5"><Clock size={14} className="mt-0.5 shrink-0" />{request.preferred_date}</p></div>
          </div>
          {request.message && <p className="text-sm text-gray-600 bg-gray-50 rounded-lg p-3 mt-3">{request.message}</p>}
          <div className="flex flex-wrap justify-between items-center gap-3 mt-4"><span className="text-xs text-gray-400">Received {new Date(request.created_at).toLocaleString('en-NG')}</span><div className="flex flex-wrap gap-2">
            {request.status === InspectionStatusEnum.pending && <><button disabled={busy} onClick={() => updateStatus(request.id, InspectionStatusEnum.confirmed)} className="text-xs font-bold px-3 py-2 rounded-lg bg-purple-600 text-white disabled:opacity-50"><CheckCircle size={13} className="inline mr-1" />Confirm</button><button disabled={busy} onClick={() => updateStatus(request.id, InspectionStatusEnum.cancelled)} className="text-xs font-bold px-3 py-2 rounded-lg bg-red-50 text-red-700 disabled:opacity-50"><XCircle size={13} className="inline mr-1" />Cancel</button></>}
            {request.status === InspectionStatusEnum.confirmed && <><button disabled={busy} onClick={() => updateStatus(request.id, InspectionStatusEnum.completed)} className="text-xs font-bold px-3 py-2 rounded-lg bg-emerald-600 text-white disabled:opacity-50"><CheckCircle size={13} className="inline mr-1" />Mark Completed</button><button disabled={busy} onClick={() => updateStatus(request.id, InspectionStatusEnum.cancelled)} className="text-xs font-bold px-3 py-2 rounded-lg bg-red-50 text-red-700 disabled:opacity-50">Cancel</button></>}
          </div></div>
        </article>;
      })}
    </div>}
  </div>;
};
