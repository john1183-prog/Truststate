import React, { createContext, useContext, useEffect, useState } from 'react';

const STORAGE_KEY = 'trust_estate_saved';
interface SavedPropertiesContextValue {
  saved: number[];
  toggleSave: (id: number) => void;
  isSaved: (id: number) => boolean;
}
const SavedPropertiesContext = createContext<SavedPropertiesContextValue | null>(null);

export const SavedPropertiesProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [saved, setSaved] = useState<number[]>(() => {
    try {
      const stored: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
      return Array.isArray(stored) ? stored.filter((id): id is number => Number.isInteger(id) && id > 0) : [];
    } catch { return []; }
  });

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(saved)); } catch { /* Keep in-memory saves if storage is unavailable. */ }
  }, [saved]);
  const toggleSave = (id: number) => setSaved((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  const isSaved = (id: number) => saved.includes(id);

  return <SavedPropertiesContext.Provider value={{ saved, toggleSave, isSaved }}>{children}</SavedPropertiesContext.Provider>;
};

export const useSavedProperties = (): SavedPropertiesContextValue => {
  const context = useContext(SavedPropertiesContext);
  if (!context) throw new Error('useSavedProperties must be used within SavedPropertiesProvider');
  return context;
};
