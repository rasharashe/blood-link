import React from 'react';
import {
  CalendarCheck,
  CheckCircle2,
  Clock,
  Home,
  MapPin,
  MessageCircle,
  Pencil,
  Phone,
  Power,
  Trash2,
  XCircle,
} from 'lucide-react';
import type { Donor } from '../types';

interface DonorCardProps {
  donor: Donor;
  onToggleAvailability: (donor: Donor) => void;
  onMarkDonated: (donor: Donor) => void;
  onEdit: (donor: Donor) => void;
  onDelete: (donor: Donor) => void;
}

export const DonorCard: React.FC<DonorCardProps> = ({
  donor,
  onToggleAvailability,
  onMarkDonated,
  onEdit,
  onDelete,
}) => {
  const cleanPhone = (donor.whatsapp || donor.phone).replace(/[^0-9]/g, '');
  const waPhone = cleanPhone.length === 10 ? `91${cleanPhone}` : cleanPhone;
  const waText = encodeURIComponent(
    `Urgent Blood Request: Looking for ${donor.blood_group} blood donor near ${donor.city_name}. Hi ${donor.full_name}, are you available to donate?`,
  );

  return (
    <div
      className={`bg-white rounded-2xl border p-4 shadow-xs transition hover:shadow-md flex flex-col justify-between gap-3.5 ${
        donor.can_donate_now ? 'border-slate-200/90' : 'border-slate-200/70 bg-slate-50/40'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div
            className={`shrink-0 w-12 h-12 rounded-xl flex items-center justify-center font-bold text-base tracking-tight border ${
              donor.can_donate_now
                ? 'bg-red-600 text-white border-red-600 shadow-xs shadow-red-600/20'
                : 'bg-rose-50 text-red-700 border-red-200'
            }`}
          >
            {donor.blood_group}
          </div>
          <div className="min-w-0">
            <h3 className="font-semibold text-slate-900 truncate">{donor.full_name}</h3>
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
          {donor.can_donate_now ? (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              <CheckCircle2 className="w-3 h-3" />
              Available
            </span>
          ) : !donor.is_available ? (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">
              <XCircle className="w-3 h-3" />
              Unavailable
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
              <Clock className="w-3 h-3" />
              {donor.days_until_eligible}d cooldown
            </span>
          )}
        </div>
      </div>

      {(donor.address_note || donor.notes || donor.last_donated_date) && (
        <div className="text-xs text-slate-600 bg-slate-50 rounded-xl px-3 py-2 space-y-1 border border-slate-100">
          {donor.address_note && (
            <p className="truncate">
              <span className="text-slate-400">Area:</span> {donor.address_note}
            </p>
          )}
          <p>
            <span className="text-slate-400">Last Donated:</span>{' '}
            {donor.last_donated_date ? (
              <>
                {donor.last_donated_date} ({donor.days_since_donation}d ago)
              </>
            ) : (
              'No recent donation recorded'
            )}
          </p>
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
            onClick={() => onMarkDonated(donor)}
            title="Mark as donated today (starts 90-day cooldown)"
            className="p-1.5 rounded-lg text-slate-500 hover:text-red-700 hover:bg-rose-50 transition cursor-pointer"
          >
            <CalendarCheck className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => onToggleAvailability(donor)}
            title={donor.is_available ? 'Mark unavailable' : 'Mark available'}
            className={`p-1.5 rounded-lg transition cursor-pointer ${
              donor.is_available
                ? 'text-emerald-600 hover:bg-emerald-50'
                : 'text-slate-400 hover:text-emerald-600 hover:bg-slate-100'
            }`}
          >
            <Power className="w-4 h-4" />
          </button>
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
