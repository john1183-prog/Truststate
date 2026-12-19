import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, Search } from 'lucide-react';
import api from '../api';
import { PropertyRead } from '../types';
import { PropertyCard } from '../components/PropertyCard';
import { useSavedProperties } from '../hooks/useSavedProperties';

export const SavedPropertiesPage: React.FC = () => {
  const { saved } = useSavedProperties();
  const [properties, setProperties] = useState<PropertyRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.get<PropertyRead[]>('/properties/')
      .then((response) => { if (active) setProperties(response.data); })
      .catch(() => { if (active) setError('Saved listings could not be loaded. Please try again.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const savedProperties = useMemo(() => properties.filter((property) => saved.includes(property.id)), [properties, saved]);
  const unavailableCount = Math.max(0, saved.length - savedProperties.length);

  return <div className="flex-1 bg-[#F8F6F1] min-h-full">
    <div className="max-w-7xl mx-auto px-4 py-10">
      <div className="flex items-center gap-3 mb-2"><Heart size={24} className="text-[#C9A84C]" /><h1 className="text-2xl sm:text-3xl font-black text-[#0A0A0A]">Saved Properties</h1></div>
      <p className="text-sm text-gray-500 mb-7">Your saved listings stay on this device. No account required.</p>
      {error && <div role="alert" className="bg-red-50 text-red-700 p-3 rounded-xl text-sm mb-5">{error}</div>}
      {unavailableCount > 0 && <p className="text-xs text-amber-800 bg-amber-50 border border-amber-100 rounded-lg p-3 mb-5">{unavailableCount} saved {unavailableCount === 1 ? 'listing is' : 'listings are'} no longer publicly available.</p>}
      {loading ? <div className="py-20 text-center text-gray-500">Loading your saved listings...</div> : savedProperties.length === 0 ? <div className="bg-white rounded-2xl border border-gray-100 p-10 sm:p-16 text-center"><Heart size={42} className="text-gray-300 mx-auto mb-4" /><h2 className="font-black text-lg text-[#0A0A0A]">No available saved properties</h2><p className="text-sm text-gray-500 mt-2">Save a property from its card or details page and it will appear here.</p><Link to="/" className="inline-flex items-center gap-2 mt-6 bg-[#C9A84C] text-black font-bold px-5 py-3 rounded-xl"><Search size={16} /> Browse Properties</Link></div> : <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">{savedProperties.map((property) => <PropertyCard key={property.id} property={property} />)}</div>}
    </div>
  </div>;
};
