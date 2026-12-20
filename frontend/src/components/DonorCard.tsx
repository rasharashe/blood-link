import React from 'react';
import {
  Home,
  MapPin,
  MessageCircle,
  Pencil,
  Phone,
  Trash2,
} from 'lucide-react';
import { formatFullName, type Donor, type GenderType } from '../types';

interface DonorCardProps {
  donor: Donor;
  onEdit: (donor: Donor) => void;
  onDelete: (donor: Donor) => void;
}

const GenderAvatarBadge: React.FC<{ gender: GenderType }> = ({ gender }) => {
  if (gender === 'Female') {
    return (
      <div
        title="Female donor"
        className="inline-flex items-center gap-1.5 pl-1.5 pr-2.5 py-1 rounded-full bg-pink-50 text-pink-700 border border-pink-200 text-[11px] font-semibold"
      >
        <span className="w-5 h-5 rounded-full bg-pink-100 flex items-center justify-center shrink-0">
          <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 text-pink-600" fill="currentColor" aria-hidden="true">
            <path d="M12 2.5a4 4 0 0 0-4 4c0 1.4.4 2.8.8 4-.7.3-1.3.9-1.3 1.7 0 .3.2.5.5.5h8c.3 0 .5-.2.5-.5 0-.8-.6-1.4-1.3-1.7.4-1.2.8-2.6.8-4a4 4 0 0 0-4-4Zm0 12c-3.9 0-6.5 2-6.5 4.8 0 .7.5 1.2 1.2 1.2h10.6c.7 0 1.2-.5 1.2-1.2 0-2.8-2.6-4.8-6.5-4.8Z" />
          </svg>
        </span>
        Female
      </div>
    );
  }

  if (gender === 'Other') {
    return (
      <div
        title="Donor"
        className="inline-flex items-center gap-1.5 pl-1.5 pr-2.5 py-1 rounded-full bg-slate-100 text-slate-700 border border-slate-200 text-[11px] font-semibold"
      >
        <span className="w-5 h-5 rounded-full bg-slate-200 flex items-center justify-center shrink-0">
          <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 text-slate-600" fill="currentColor" aria-hidden="true">
            <path d="M12 12a4.2 4.2 0 1 0-4.2-4.2A4.2 4.2 0 0 0 12 12Zm0 2c-3.8 0-6.5 2-6.5 4.6 0 .8.6 1.4 1.4 1.4h10.2c.8 0 1.4-.6 1.4-1.4C18.5 16 15.8 14 12 14Z" />
          </svg>
        </span>
        Other
      </div>
    );
  }

  return (
    <div
      title="Male donor"
      className="inline-flex items-center gap-1.5 pl-1.5 pr-2.5 py-1 rounded-full bg-sky-50 text-sky-700 border border-sky-200 text-[11px] font-semibold"
    >
      <span className="w-5 h-5 rounded-full bg-sky-100 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 24 24" className="w-3.5 h-3.5 text-sky-600" fill="currentColor" aria-hidden="true">
          <path d="M12 12a4.2 4.2 0 1 0-4.2-4.2A4.2 4.2 0 0 0 12 12Zm0 2c-3.8 0-6.5 2-6.5 4.6 0 .8.6 1.4 1.4 1.4h10.2c.8 0 1.4-.6 1.4-1.4C18.5 16 15.8 14 12 14Z" />
        </svg>
      </span>
      Male
    </div>
  );
};

export const DonorCard: React.FC<DonorCardProps> = ({
  donor,
  onEdit,
  onDelete,
}) => {
  const displayName = formatFullName(donor.full_name);
  const cleanPhone = (donor.whatsapp || donor.phone).replace(/[^0-9]/g, '');
  const waPhone = cleanPhone.length === 10 ? `91${cleanPhone}` : cleanPhone;
  const waText = encodeURIComponent(
    `Urgent Blood Request: Looking for ${donor.blood_group} blood donor near ${donor.city_name}. Hi ${displayName}, are you available to donate?`,
  );

  return (
    <div className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-xs transition hover:shadow-md flex flex-col justify-between gap-3.5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="shrink-0 w-12 h-12 rounded-xl flex items-center justify-center font-bold text-base tracking-tight border bg-red-600 text-white border-red-600 shadow-xs shadow-red-600/20">
            {donor.blood_group}
          </div>
          <div className="min-w-0">
            <h3 className="font-semibold text-slate-900 truncate">{displayName}</h3>
            {donor.house_name && (
              <p className="flex items-center gap-1 text-xs font-medium text-slate-700 truncate mt-0.5">
                <Home className="w-3 h-3 text-slate-400 shrink-0" />
                <span className="truncate">{donor.house_name}</span>
              </p>
            )}
            <p className="text-xs text-slate-500 mt-0.5">
              {donor.age} yrs · {donor.gender} · <span className="font-medium text-slate-700">{donor.phone}</span>
            </p>
            <div className="flex items-center gap-1 text-xs text-slate-500 mt-1">
              <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <span className="truncate">
                {donor.city_name}, {donor.panchayat_name}
              </span>
            </div>
          </div>
        </div>

        <div className="shrink-0">
          <GenderAvatarBadge gender={donor.gender} />
        </div>
      </div>

      {(donor.address_note || donor.notes || donor.last_donated_date) && (
        <div className="text-xs text-slate-600 bg-slate-50 rounded-xl px-3 py-2 space-y-1 border border-slate-100">
          {donor.address_note && (
            <p className="truncate">
              <span className="text-slate-400">Area:</span> {donor.address_note}
            </p>
          )}
          {/* <p>
            <span className="text-slate-400">Last Donated:</span>{' '}
            {donor.last_donated_date ? (
              <>
                {donor.last_donated_date} ({donor.days_since_donation}d ago)
              </>
            ) : (
              'No recent donation recorded'
            )}
          </p> */}
          {donor.notes && (
            <p className="text-slate-500 line-clamp-1">
              <span className="text-slate-400">Note:</span> {donor.notes}
            </p>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-100">
        <div className="flex items-center gap-1.5">
          <a
            href={`tel:${donor.phone}`}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium transition"
          >
            <Phone className="w-3.5 h-3.5" />
            Call
          </a>
          <a
            href={`https://wa.me/${waPhone}?text=${waText}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium transition"
          >
            <MessageCircle className="w-3.5 h-3.5" />
            WhatsApp
          </a>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onEdit(donor)}
            title="Edit donor"
            className="p-1.5 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition cursor-pointer"
          >
            <Pencil className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => onDelete(donor)}
            title="Delete donor"
            className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
