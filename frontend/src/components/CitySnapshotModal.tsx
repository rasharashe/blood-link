import React, { useMemo, useState } from 'react';
import { ArrowUpDown, Check, Copy, Droplets, MapPin, X } from 'lucide-react';
import type { OrgHierarchy } from '../types';

interface CitySnapshotModalProps {
  open: boolean;
  hierarchy: OrgHierarchy;
  onClose: () => void;
}

/**
 * Clean, screenshot-ready Area Summary card modal for Super Admin and scoped coordinators.
 */
export const CitySnapshotModal: React.FC<CitySnapshotModalProps> = ({
  open,
  hierarchy,
  onClose,
}) => {
  const [sortBy, setSortBy] = useState<'count' | 'name'>('count');
  const [showLocationSub, setShowLocationSub] = useState(false);
  const [filterDistrictId, setFilterDistrictId] = useState<number | ''>('');
  const [filterMandalamId, setFilterMandalamId] = useState<number | ''>('');
  const [filterPanchayatId, setFilterPanchayatId] = useState<number | ''>('');
  const [customTitle, setCustomTitle] = useState('');
  const [copied, setCopied] = useState(false);

  const availableMandalams = useMemo(
    () =>
      hierarchy.mandalams.filter(
        (m) => !filterDistrictId || m.district_id === filterDistrictId,
      ),
    [hierarchy.mandalams, filterDistrictId],
  );

  const availablePanchayats = useMemo(() => {
    const allowedMandalamIds = new Set(availableMandalams.map((m) => m.id));
    return hierarchy.panchayats.filter((p) =>
      filterMandalamId ? p.mandalam_id === filterMandalamId : allowedMandalamIds.has(p.mandalam_id),
    );
  }, [hierarchy.panchayats, availableMandalams, filterMandalamId]);

  const cityRows = useMemo(() => {
    const panchayatMap = new Map(hierarchy.panchayats.map((p) => [p.id, p]));
    const mandalamMap = new Map(hierarchy.mandalams.map((m) => [m.id, m]));
    const districtMap = new Map(hierarchy.districts.map((d) => [d.id, d]));

    const rows = hierarchy.cities
      .map((c) => {
        const panchayat = panchayatMap.get(c.panchayat_id);
        const mandalam = panchayat ? mandalamMap.get(panchayat.mandalam_id) : undefined;
        const district = mandalam ? districtMap.get(mandalam.district_id) : undefined;
        return {
          id: c.id,
          name: c.name,
          donorCount: c.donor_count,
          panchayatId: panchayat?.id,
          panchayatName: panchayat?.name || '',
          mandalamId: mandalam?.id,
          mandalamName: mandalam?.name || '',
          districtId: district?.id,
          districtName: district?.name || '',
        };
      })
      .filter((r) => {
        if (filterDistrictId && r.districtId !== filterDistrictId) return false;
        if (filterMandalamId && r.mandalamId !== filterMandalamId) return false;
        if (filterPanchayatId && r.panchayatId !== filterPanchayatId) return false;
        return true;
      });

    return rows.sort((a, b) => {
      if (sortBy === 'count') {
        if (b.donorCount !== a.donorCount) return b.donorCount - a.donorCount;
      }
      return a.name.localeCompare(b.name);
    });
  }, [hierarchy, sortBy, filterDistrictId, filterMandalamId, filterPanchayatId]);

  const headerScopeLabel = useMemo(() => {
    if (customTitle.trim()) return customTitle.trim();
    const districts = Array.from(new Set(cityRows.map((r) => r.districtName).filter(Boolean)));
    const mandalams = Array.from(new Set(cityRows.map((r) => r.mandalamName).filter(Boolean)));
    const panchayats = Array.from(new Set(cityRows.map((r) => r.panchayatName).filter(Boolean)));

    const parts: string[] = [];
    if (panchayats.length === 1) parts.push(panchayats[0]);
    if (mandalams.length === 1) parts.push(`${mandalams[0]} Mandalam`);
    if (districts.length === 1) parts.push(`${districts[0]} District`);

    if (parts.length > 0) return parts.join(' · ');
    if (districts.length > 1) return districts.join(', ');
    if (hierarchy.districts.length === 1) return `${hierarchy.districts[0].name} District`;
    return 'All Areas';
  }, [cityRows, customTitle, hierarchy.districts]);

  if (!open) return null;

  const totalRegistered = cityRows.reduce((sum, item) => sum + item.donorCount, 0);
  const todayLabel = new Date().toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });

  const gridColsClass =
    cityRows.length <= 2
      ? 'grid-cols-1 sm:grid-cols-2'
      : cityRows.length <= 6
        ? 'grid-cols-2 sm:grid-cols-3'
        : 'grid-cols-2 sm:grid-cols-3 md:grid-cols-4';

  const handleCopyText = async () => {
    const lines = cityRows.map((c) => `${c.name}: ${c.donorCount}`);
    await navigator.clipboard.writeText(lines.join('\n'));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/65 backdrop-blur-xs flex items-center justify-center p-3 sm:p-5 overflow-y-auto">
      <div className="w-full max-w-4xl space-y-2.5 my-auto">
        {/* Controls Bar (outside the screenshot card for clean capture) */}
        <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-white">
          <div className="flex flex-wrap items-center gap-2">
            {hierarchy.districts.length > 1 && (
              <select
                value={filterDistrictId}
                onChange={(e) => {
                  setFilterDistrictId(e.target.value ? Number(e.target.value) : '');
                  setFilterMandalamId('');
                  setFilterPanchayatId('');
                }}
                className="px-2.5 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-semibold border border-white/20 outline-none"
              >
                <option value="" className="text-slate-900">
                  All Districts
                </option>
                {hierarchy.districts.map((d) => (
                  <option key={d.id} value={d.id} className="text-slate-900">
                    {d.name}
                  </option>
                ))}
              </select>
            )}

            {availableMandalams.length > 1 && (
              <select
                value={filterMandalamId}
                onChange={(e) => {
                  setFilterMandalamId(e.target.value ? Number(e.target.value) : '');
                  setFilterPanchayatId('');
                }}
                className="px-2.5 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-semibold border border-white/20 outline-none"
              >
                <option value="" className="text-slate-900">
                  All Mandalams
                </option>
                {availableMandalams.map((m) => (
                  <option key={m.id} value={m.id} className="text-slate-900">
                    {m.name}
                  </option>
                ))}
              </select>
            )}

            {availablePanchayats.length > 1 && (
              <select
                value={filterPanchayatId}
                onChange={(e) =>
                  setFilterPanchayatId(e.target.value ? Number(e.target.value) : '')
                }
                className="px-2.5 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-semibold border border-white/20 outline-none"
              >
                <option value="" className="text-slate-900">
                  All Panchayats
                </option>
                {availablePanchayats.map((p) => (
                  <option key={p.id} value={p.id} className="text-slate-900">
                    {p.name}
                  </option>
                ))}
              </select>
            )}

            <input
              type="text"
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="Custom heading (optional)..."
              className="px-2.5 py-1.5 rounded-xl bg-white/15 placeholder:text-white/65 text-white text-xs font-medium border border-white/20 outline-none w-44"
            />

            <button
              type="button"
              onClick={() => setSortBy((prev) => (prev === 'count' ? 'name' : 'count'))}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-xs font-semibold cursor-pointer"
            >
              <ArrowUpDown className="w-3.5 h-3.5" />
              Sort: {sortBy === 'count' ? 'Highest Count' : 'A–Z'}
            </button>
            <button
              type="button"
              onClick={() => setShowLocationSub((prev) => !prev)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-xs font-semibold cursor-pointer"
            >
              {showLocationSub ? 'Hide Sub-Area' : 'Show Sub-Area'}
            </button>
            <button
              type="button"
              onClick={handleCopyText}
              disabled={cityRows.length === 0}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 disabled:opacity-50 text-xs font-semibold cursor-pointer"
            >
              {copied ? (
                <Check className="w-3.5 h-3.5 text-emerald-300" />
              ) : (
                <Copy className="w-3.5 h-3.5" />
              )}
              {copied ? 'Copied' : 'Copy Text'}
            </button>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-xs font-semibold cursor-pointer"
          >
            <X className="w-4 h-4" />
            Close
          </button>
        </div>

        {/* Screenshot-Ready Poster Card */}
        <div className="rounded-3xl overflow-hidden bg-white shadow-2xl border border-slate-200">
          {/* Branded Header */}
          <div className="bg-gradient-to-r from-red-700 via-red-600 to-rose-600 px-6 py-5 text-white flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3.5 min-w-0">
              <div className="w-12 h-12 rounded-2xl bg-white/15 border border-white/25 flex items-center justify-center shrink-0">
                <Droplets className="w-6 h-6 text-white" />
              </div>
              <div className="min-w-0">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white/20 text-[11px] font-bold tracking-wide text-white mb-1">
                  <MapPin className="w-3 h-3 shrink-0" />
                  <span>{headerScopeLabel}</span>
                </div>
                <h2 className="text-xl font-extrabold tracking-tight leading-tight">
                  BloodLink · Area Registrations
                </h2>
                <p className="text-xs text-rose-100 mt-0.5">
                  Area-wise Total Registered Donors · {todayLabel}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <div className="bg-white/15 border border-white/20 rounded-2xl px-4 py-2 text-center min-w-[90px]">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-rose-100">
                  Areas
                </div>
                <div className="text-2xl font-extrabold leading-tight">{cityRows.length}</div>
              </div>
              <div className="bg-white text-red-700 rounded-2xl px-4 py-2 text-center shadow-sm min-w-[110px]">
                <div className="text-[10px] font-bold uppercase tracking-wider text-red-500">
                  Total Donors
                </div>
                <div className="text-2xl font-extrabold leading-tight">{totalRegistered}</div>
              </div>
            </div>
          </div>

          {/* All Areas Grid */}
          <div className="p-5 sm:p-6 bg-slate-50/70">
            {cityRows.length === 0 ? (
              <div className="text-center py-10 text-sm text-slate-500">
                No Areas added yet.
              </div>
            ) : (
              <div className={`grid ${gridColsClass} gap-3`}>
                {cityRows.map((city, idx) => (
                  <div
                    key={city.id}
                    className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-xs flex flex-col justify-between gap-2.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-start gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-red-500 shrink-0 mt-0.5" />
                          <h3 className="text-sm font-bold text-slate-900 leading-snug break-words">
                            {city.name}
                          </h3>
                        </div>
                        {showLocationSub && (
                          <p className="text-[11px] text-slate-500 truncate mt-0.5">
                            {[city.mandalamName, city.districtName].filter(Boolean).join(' · ') ||
                              city.panchayatName}
                          </p>
                        )}
                      </div>
                      <span className="text-[10px] font-bold text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded-md shrink-0">
                        #{idx + 1}
                      </span>
                    </div>

                    <div className="pt-2 border-t border-slate-100 flex items-baseline justify-between">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        Registered
                      </span>
                      <span className="text-2xl font-extrabold text-red-600 tabular-nums leading-none">
                        {city.donorCount}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
