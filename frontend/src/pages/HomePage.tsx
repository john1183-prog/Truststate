import React, { useEffect, useState, useCallback, useRef } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import { PropertyRead, PropertyTypeEnum, PropertyFilters } from '../types';
import { PropertyCard } from '../components/PropertyCard';
import { FilterBar } from '../components/FilterBar';
import { Search, Sparkles, CheckCircle, Clock } from 'lucide-react';

export const HomePage: React.FC = () => {
  const [properties, setProperties] = useState<PropertyRead[]>([]);
  const [recentlyAdded, setRecentlyAdded] = useState<PropertyRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const latestRequest = useRef(0);

  // Hero search inputs (kept separate from filters so typing doesn't spam requests until debounced)
  const [neighborhoodInput, setNeighborhoodInput] = useState('');
  const [typeInput, setTypeInput] = useState<PropertyTypeEnum | ''>('');

  // Everything else — price, bedrooms, verified, sort — lives here, fetched server-side
  const [filters, setFilters] = useState<PropertyFilters>({ sort: 'newest' });

  // Debounce neighborhood text input so we don't fire a request on every keystroke
  useEffect(() => {
    const timeout = setTimeout(() => {
      setFilters((prev) => ({ ...prev, neighborhood: neighborhoodInput || undefined }));
    }, 400);
    return () => clearTimeout(timeout);
  }, [neighborhoodInput]);

  useEffect(() => {
    setFilters((prev) => ({ ...prev, property_type: typeInput || undefined }));
  }, [typeInput]);

  const fetchProperties = useCallback(async (searchFilters: PropertyFilters = filters) => {
    const requestId = ++latestRequest.current;
    try {
      setLoading(true);
      const params: Record<string, string | number | boolean> = {};
      if (searchFilters.neighborhood) params.neighborhood = searchFilters.neighborhood;
      if (searchFilters.property_type) params.property_type = searchFilters.property_type;
      if (searchFilters.min_price !== undefined) params.min_price = searchFilters.min_price;
      if (searchFilters.max_price !== undefined) params.max_price = searchFilters.max_price;
      if (searchFilters.bedrooms !== undefined) params.bedrooms = searchFilters.bedrooms;
      if (searchFilters.verified_only) params.verified_only = true;
      if (searchFilters.sort) params.sort = searchFilters.sort;

      const response = await api.get<PropertyRead[]>('/properties/', { params });
      if (requestId === latestRequest.current) {
        setProperties(response.data);
        setError(null);
      }
    } catch {
      if (requestId === latestRequest.current) setError('Failed to load properties. Please try again later.');
    } finally {
      if (requestId === latestRequest.current) setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchProperties();
  }, [fetchProperties]);

  // Recently added — fetched once, unfiltered, newest-first (independent of the user's active filters)
  useEffect(() => {
    api.get<PropertyRead[]>('/properties/', { params: { sort: 'newest' } })
      .then((res) => setRecentlyAdded(res.data.slice(0, 3)))
      .catch(() => { /* non-critical section, fail silently */ });
  }, []);

  const hasActiveFilters =
    !!neighborhoodInput || !!typeInput || !!filters.neighborhood || !!filters.property_type ||
    filters.min_price !== undefined || filters.max_price !== undefined ||
    filters.bedrooms !== undefined || filters.verified_only;

  return (
    <div className="min-h-screen bg-[#F8F6F1]">

      {/* ── Hero ──────────────────────────────────────────────────────────── */}
      <section className="bg-[#101114] text-white pt-20 md:pt-28 pb-24 md:pb-28 px-4 relative overflow-hidden">
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-[#806018] via-[#E5C66D] to-[#806018]" />
        <div aria-hidden="true" className="absolute -top-40 -right-24 h-[34rem] w-[34rem] rounded-full blur-3xl opacity-20" style={{ background: "radial-gradient(circle, #C9A84C 0%, transparent 68%)" }} />
        <div aria-hidden="true" className="absolute -bottom-64 -left-40 h-[34rem] w-[34rem] rounded-full blur-3xl opacity-10" style={{ background: "radial-gradient(circle, #8A6B1F 0%, transparent 68%)" }} />

        <div className="max-w-6xl mx-auto text-center relative z-10">
          <div className="inline-flex items-center gap-2 bg-white/[0.07] text-[#E8CC83] text-[11px] font-extrabold px-4 py-2 rounded-full mb-7 uppercase tracking-[0.17em] border border-[#C9A84C]/35 shadow-lg shadow-black/10">
            <CheckCircle size={13} />
            Admin-reviewed Listings
          </div>

          <h1 className="text-[2.65rem] sm:text-5xl md:text-7xl font-black tracking-[-0.055em] leading-[1.04] mb-6">
            Find a home you can<br />
            <span className="bg-gradient-to-r from-[#F1D98F] via-[#C9A84C] to-[#A9822F] bg-clip-text text-transparent">actually trust.</span>
          </h1>
          <p className="text-white/65 text-base md:text-lg leading-relaxed max-w-2xl mx-auto mb-10">
            Browse properties reviewed by the Trust Estate team, with clear agent details and enquiry paths.
          </p>

          {/* Search bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              fetchProperties({ ...filters, neighborhood: neighborhoodInput || undefined, property_type: typeInput || undefined });
            }}
            className="bg-white rounded-[1.35rem] p-2.5 flex flex-col md:flex-row max-w-4xl mx-auto shadow-[0_24px_70px_rgba(0,0,0,0.34)] gap-2 border border-white/70"
          >
            <div className="flex-1 relative flex items-center">
              <Search className="absolute left-4 text-gray-400" size={18} />
              <input
                type="text"
                placeholder="Search by neighbourhood — Lekki, Ikoyi, Yaba…"
                className="w-full pl-11 pr-4 py-3.5 rounded-xl text-gray-900 text-sm placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-[#C9A84C]"
                value={neighborhoodInput}
                onChange={(e) => setNeighborhoodInput(e.target.value)}
              />
            </div>

            <select
              className="px-4 py-3.5 rounded-xl text-gray-900 bg-[#F7F6F2] text-sm focus:outline-none focus:ring-2 focus:ring-[#C9A84C] md:w-44 border border-gray-100"
              value={typeInput}
              onChange={(e) => setTypeInput(e.target.value as PropertyTypeEnum | '')}
            >
              <option value="">All Types</option>
              <option value="rent">For Rent</option>
              <option value="sale">For Sale</option>
              <option value="short_let">Short Let</option>
            </select>

            <button
              type="submit"
              className="bg-[#C9A84C] hover:bg-[#D8B85F] text-[#17130A] font-extrabold px-8 py-3.5 rounded-xl transition-all hover:-translate-y-0.5 hover:shadow-lg hover:shadow-[#C9A84C]/20 text-sm"
            >
              Search
            </button>
          </form>
        </div>
      </section>

      {/* ── Trust strip ───────────────────────────────────────────────────── */}
      <section className="bg-white border-b border-[#E9E7E0] py-5 px-4 shadow-[0_2px_10px_rgba(16,17,20,0.025)]">
        <div className="max-w-6xl mx-auto flex flex-wrap justify-center gap-x-8 gap-y-3 text-[13px] text-[#62656D] font-semibold">
          {[
            'Admin-reviewed property listings',
            'Agent identity checks',
            'Direct WhatsApp & phone contact',
            'Clear enquiry paths',
          ].map((t) => (
            <div key={t} className="flex items-center gap-1.5">
              <CheckCircle size={14} className="text-[#C9A84C]" />
              {t}
            </div>
          ))}
        </div>
      </section>

      <main className="max-w-7xl mx-auto px-4 py-14 md:py-16 space-y-20 md:space-y-24">

        {/* ── Recently Added — only shown when no filters are active ─────── */}
        {!hasActiveFilters && recentlyAdded.length > 0 && (
          <section>
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-2">
                <Clock size={20} className="text-[#C9A84C]" />
                <h2 className="text-xl font-black text-[#0A0A0A]">Recently Added</h2>
              </div>
              <span className="text-xs font-bold text-[#8A6B1F] uppercase tracking-wider">Latest additions</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {recentlyAdded.map((p) => (
                <PropertyCard key={p.id} property={p} />
              ))}
            </div>
          </section>
        )}

        {/* ── All Admin-reviewed Listings ─────────────────────────────────────── */}
        <section className="space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles size={20} className="text-[#C9A84C]" />
              <div>
                <h2 className="text-xl font-black text-[#0A0A0A]">
                  {hasActiveFilters ? 'Search Results' : 'Admin-reviewed Properties'}
                </h2>
                {!loading && (
                  <p className="text-gray-400 text-sm mt-0.5">
                    {properties.length} {properties.length === 1 ? 'property' : 'properties'} found
                  </p>
                )}
              </div>
            </div>
          </div>

          <FilterBar
            filters={filters}
            onChange={setFilters}
            onClearAll={() => {
              setNeighborhoodInput('');
              setTypeInput('');
              setFilters({ sort: 'newest' });
            }}
          />

          {loading ? (
            <div className="flex justify-center items-center py-20">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-[#C9A84C]" />
            </div>
          ) : error ? (
            <div className="bg-red-50 text-red-600 p-5 rounded-xl text-center text-sm">{error}</div>
          ) : properties.length === 0 ? (
            <div className="bg-white p-12 rounded-2xl text-center border border-gray-100 shadow-sm">
              <Search size={40} className="text-gray-300 mx-auto mb-3" />
              <h3 className="text-lg font-bold text-gray-900 mb-2">No properties found</h3>
              <p className="text-gray-400 text-sm">Try a different neighbourhood, price range, or property type.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {properties.map((p) => (
                <PropertyCard key={p.id} property={p} />
              ))}
            </div>
          )}
        </section>

        {/* ── Platform principles ───────────────────────────────────────── */}
        <section className="grid grid-cols-1 lg:grid-cols-[0.85fr_1.15fr] gap-8 lg:gap-14 items-center">
          <div className="max-w-lg">
            <p className="text-[#806018] text-[11px] font-extrabold uppercase tracking-[0.18em] mb-3">A clearer way to find property</p>
            <h2 className="text-3xl md:text-4xl font-black tracking-[-0.045em] leading-tight text-[#101114]">Confidence starts with better information.</h2>
            <p className="text-[#62656D] leading-relaxed mt-4">Explore listings with visible agent details, clear pricing and a direct route to ask questions. We make the information easier to assess, while leaving your final checks in your hands.</p>
            <Link to="/legal" className="inline-flex items-center gap-2 mt-6 text-sm font-extrabold text-[#806018] hover:text-[#101114] transition-colors">Explore legal services <span aria-hidden="true">→</span></Link>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <article className="rounded-2xl border border-[#E9E7E0] bg-white p-5 shadow-[0_8px_26px_rgba(16,17,20,0.04)]">
              <div className="w-10 h-10 rounded-xl bg-[#FBF5E6] text-[#806018] flex items-center justify-center mb-5"><CheckCircle size={20}/></div>
              <h3 className="font-extrabold text-[#101114]">Reviewed listings</h3>
              <p className="text-sm text-[#62656D] leading-relaxed mt-2">Listings are reviewed by the Trust Estate team before appearing publicly.</p>
            </article>
            <article className="rounded-2xl border border-[#E9E7E0] bg-white p-5 shadow-[0_8px_26px_rgba(16,17,20,0.04)]">
              <div className="w-10 h-10 rounded-xl bg-[#FBF5E6] text-[#806018] flex items-center justify-center mb-5"><Search size={20}/></div>
              <h3 className="font-extrabold text-[#101114]">Useful details</h3>
              <p className="text-sm text-[#62656D] leading-relaxed mt-2">Compare location, property features and pricing before making contact.</p>
            </article>
            <article className="rounded-2xl border border-[#E9E7E0] bg-white p-5 shadow-[0_8px_26px_rgba(16,17,20,0.04)]">
              <div className="w-10 h-10 rounded-xl bg-[#FBF5E6] text-[#806018] flex items-center justify-center mb-5"><Clock size={20}/></div>
              <h3 className="font-extrabold text-[#101114]">Your next step</h3>
              <p className="text-sm text-[#62656D] leading-relaxed mt-2">Contact the agent directly or request an inspection through the platform.</p>
            </article>
          </div>
        </section>

        {/* ── Are you an agent CTA ──────────────────────────────────────── */}
        <section className="bg-[#0A0A0A] rounded-3xl p-10 md:p-14 text-center relative overflow-hidden">
          <div className="absolute top-0 left-0 right-0 h-0.5 bg-[#C9A84C]" />
          <p className="text-[#C9A84C] text-xs font-black uppercase tracking-widest mb-3">For Agents & Landlords</p>
          <h2 className="text-3xl font-black text-white mb-3">List your property today.</h2>
          <p className="text-white/50 text-sm max-w-md mx-auto mb-8">
            Reach serious buyers and tenants. Get verified. Stand out on Nigeria's most trusted property platform.
          </p>
          <Link
            to="/agent"
            className="inline-flex items-center gap-2 bg-[#C9A84C] hover:bg-[#b8963e] text-black font-black px-8 py-4 rounded-xl transition-colors text-sm"
          >
            List a Property
          </Link>
        </section>

      </main>
    </div>
  );
};
