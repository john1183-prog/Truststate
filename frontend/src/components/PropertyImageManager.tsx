import React, { useState } from 'react';
import { ImagePlus, Star, Trash2, Loader2, AlertCircle } from 'lucide-react';
import api from '../api';
import { PropertyImageRead } from '../types';

interface PropertyImageManagerProps {
  propertyId: number;
  images: PropertyImageRead[];
  onImagesChange: (images: PropertyImageRead[]) => void;
}

export const PropertyImageManager: React.FC<PropertyImageManagerProps> = ({
  propertyId,
  images,
  onImagesChange,
}) => {
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const uploadImages = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = '';
    if (!files.length) return;

    setBusy(true);
    setError(null);
    let nextImages = [...images];
    try {
      for (const file of files) {
        const body = new FormData();
        body.append('file', file);
        const makeMain = nextImages.length === 0;
        const response = await api.post<PropertyImageRead>(
          `/properties/${propertyId}/images?is_main=${makeMain}`,
          body,
          { headers: { 'Content-Type': 'multipart/form-data' } },
        );
        nextImages = response.data.is_main
          ? [...nextImages.map(image => ({ ...image, is_main: false })), response.data]
          : [...nextImages, response.data];
      }
      onImagesChange(nextImages);
    } catch {
      onImagesChange(nextImages);
      setError('Some images could not be uploaded. Any successful uploads have been kept.');
    } finally {
      setBusy(false);
    }
  };

  const makeMain = async (imageId: number) => {
    setBusy(true);
    setError(null);
    try {
      await api.put(`/properties/${propertyId}/images/${imageId}/main`);
      onImagesChange(images.map(image => ({ ...image, is_main: image.id === imageId })));
    } catch {
      setError('Could not update the main image.');
    } finally {
      setBusy(false);
    }
  };

  const removeImage = async (image: PropertyImageRead) => {
    if (!window.confirm('Delete this property image?')) return;
    setBusy(true);
    setError(null);
    try {
      await api.delete(`/properties/${propertyId}/images/${image.id}`);
      let remaining = images.filter(item => item.id !== image.id);
      if (remaining.length && (image.is_main || !remaining.some(item => item.is_main))) {
        remaining = remaining.map((item, index) => ({ ...item, is_main: index === 0 }));
      }
      onImagesChange(remaining);
    } catch {
      setError('Could not delete this image.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-3">
      <button
        type="button"
        onClick={() => setExpanded(value => !value)}
        className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-[#C9A84C]/50 px-3 py-2 text-xs font-bold text-[#8a6a22] hover:bg-[#FBF5E6]"
      >
        <ImagePlus size={15} />
        {expanded ? 'Hide photos' : `Manage photos (${images.length})`}
      </button>

      {expanded && (
        <div className="mt-3 rounded-xl border border-gray-100 bg-gray-50 p-3">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-gray-500">Choose a main photo, add more, or remove old photos.</p>
            <label className="inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-lg bg-[#0A0A0A] px-3 py-2 text-xs font-bold text-white hover:bg-black/80">
              {busy ? <Loader2 size={14} className="animate-spin" /> : <ImagePlus size={14} />}
              Add photos
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp,.gif,image/jpeg,image/png,image/webp,image/gif"
                multiple
                disabled={busy}
                onChange={uploadImages}
                className="sr-only"
              />
            </label>
          </div>

          {error && (
            <p role="alert" className="mb-3 flex items-center gap-2 text-xs text-red-600">
              <AlertCircle size={14} /> {error}
            </p>
          )}

          {images.length === 0 ? (
            <p className="py-4 text-center text-xs text-gray-500">No photos uploaded yet.</p>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {images.map(image => (
                <div key={image.id} className="overflow-hidden rounded-lg border border-gray-200 bg-white">
                  <img src={image.cloudinary_url} alt="Property" className="aspect-[4/3] w-full object-cover" />
                  <div className="flex items-center justify-between gap-1 p-2">
                    <button
                      type="button"
                      disabled={busy || image.is_main}
                      onClick={() => makeMain(image.id)}
                      className={`inline-flex min-h-9 items-center gap-1 rounded-md px-2 text-[11px] font-bold ${image.is_main ? 'bg-[#FBF5E6] text-[#8a6a22]' : 'text-gray-600 hover:bg-gray-100'} disabled:cursor-default`}
                      aria-label={image.is_main ? 'Main photo' : 'Set as main photo'}
                    >
                      <Star size={13} fill={image.is_main ? 'currentColor' : 'none'} />
                      {image.is_main ? 'Main' : 'Make main'}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => removeImage(image)}
                      className="inline-flex min-h-9 min-w-9 items-center justify-center rounded-md text-red-600 hover:bg-red-50 disabled:opacity-50"
                      aria-label="Delete photo"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default PropertyImageManager;
