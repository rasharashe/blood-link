import React, { useEffect, useState } from 'react';
import { Building2, MapPin, Plus, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { OrgHierarchy, UnitType, User } from '../types';

interface LocationsViewProps {
  user: User;
  hierarchy: OrgHierarchy;
  onRefresh: () => void;
}

export const LocationsView: React.FC<LocationsViewProps> = ({
  user,
  hierarchy,
  onRefresh,
}) => {
  const [error, setError] = useState<string | null>(null);
  const [districtName, setDistrictName] = useState('');
  const [mandalamName, setMandalamName] = useState('');
  const [mandalamDistrictId, setMandalamDistrictId] = useState<number | ''>(
    user.scope.district_id ?? hierarchy.districts[0]?.id ?? '',
  );
  const [panchayatName, setPanchayatName] = useState('');
  const [panchayatType, setPanchayatType] = useState<UnitType>('Panchayat');
  const [panchayatMandalamId, setPanchayatMandalamId] = useState<number | ''>(
    user.scope.mandalam_id ?? hierarchy.mandalams[0]?.id ?? '',
  );
  const [cityName, setCityName] = useState('');
  const [cityPanchayatId, setCityPanchayatId] = useState<number | ''>(
    user.scope.panchayat_id ?? hierarchy.panchayats[0]?.id ?? '',
  );

  useEffect(() => {
    const hasDistrict = hierarchy.districts.some((d) => d.id === mandalamDistrictId);
    if (!hasDistrict) {
      setMandalamDistrictId(user.scope.district_id ?? hierarchy.districts[0]?.id ?? '');
    }
    const hasMandalam = hierarchy.mandalams.some((m) => m.id === panchayatMandalamId);
    if (!hasMandalam) {
      setPanchayatMandalamId(user.scope.mandalam_id ?? hierarchy.mandalams[0]?.id ?? '');
    }
    const hasPanchayat = hierarchy.panchayats.some((p) => p.id === cityPanchayatId);
    if (!hasPanchayat) {
      setCityPanchayatId(user.scope.panchayat_id ?? hierarchy.panchayats[0]?.id ?? '');
    }
  }, [hierarchy, user.scope, mandalamDistrictId, panchayatMandalamId, cityPanchayatId]);

  const handleAddDistrict = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!districtName.trim()) return;
    setError(null);
    try {
      const created = await api.createDistrict(districtName.trim());
      setDistrictName('');
      setMandalamDistrictId(created.id);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add District');
    }
  };

  const handleAddMandalam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mandalamName.trim()) return;
    if (user.role === 'super_admin' && !mandalamDistrictId) {
      setError('Select a District first');
      return;
    }
    setError(null);
    try {
      const created = await api.createMandalam(
        mandalamName.trim(),
        mandalamDistrictId ? Number(mandalamDistrictId) : undefined,
      );
      setMandalamName('');
      setPanchayatMandalamId(created.id);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add Mandalam');
    }
  };

  const handleAddPanchayat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!panchayatName.trim() || !panchayatMandalamId) return;
    setError(null);
    try {
      const created = await api.createPanchayat(
        panchayatName.trim(),
        panchayatType,
        Number(panchayatMandalamId),
      );
      setPanchayatName('');
      setCityPanchayatId(created.id);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add Panchayat');
    }
  };

  const handleAddCity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cityName.trim() || !cityPanchayatId) return;
    setError(null);
    try {
      await api.createCity(cityName.trim(), Number(cityPanchayatId));
      setCityName('');
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add Area');
    }
  };

  const handleDeleteDistrict = async (id: number, name: string, donorCount: number) => {
    const warn =
      donorCount > 0
        ? `Delete "${name} District"?\n\nWARNING: This will also delete all Mandalams, Panchayats, Areas, assigned users, and ${donorCount} registered donor(s) under it!`
        : `Delete "${name} District"? All Mandalams, Panchayats, Areas, and users under it will also be deleted.`;
    if (!window.confirm(warn)) return;
    setError(null);
    try {
      await api.deleteDistrict(id);
      if (mandalamDistrictId === id) setMandalamDistrictId('');
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete District');
    }
  };

  const handleDeleteMandalam = async (id: number, name: string, donorCount: number) => {
    const warn =
      donorCount > 0
        ? `Delete "${name} Mandalam"?\n\nWARNING: This will also delete all Panchayats, Areas, assigned users, and ${donorCount} registered donor(s) under it!`
        : `Delete "${name} Mandalam"? All Panchayats, Areas, and users under it will also be deleted.`;
    if (!window.confirm(warn)) return;
    setError(null);
    try {
      await api.deleteMandalam(id);
      if (panchayatMandalamId === id) setPanchayatMandalamId('');
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete Mandalam');
    }
  };

  const handleDeletePanchayat = async (id: number, name: string, donorCount: number) => {
    const warn =
      donorCount > 0
        ? `Delete "${name}"?\n\nWARNING: This will also delete all Areas, assigned users, and ${donorCount} registered donor(s) under it!`
        : `Delete "${name}"? All Areas and users under it will also be deleted.`;
    if (!window.confirm(warn)) return;
    setError(null);
    try {
      await api.deletePanchayat(id);
      if (cityPanchayatId === id) setCityPanchayatId('');
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete Panchayat');
    }
  };

  const handleDeleteCity = async (id: number, name: string, donorCount: number) => {
    const warn =
      donorCount > 0
        ? `Delete Area "${name}"?\n\nWARNING: This will also delete its Area Coordinator accounts and ${donorCount} registered donor(s)!`
        : `Delete Area "${name}"? Any Area Coordinator assigned to it will also be removed.`;
    if (!window.confirm(warn)) return;
    setError(null);
    try {
      await api.deleteCity(id);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete Area');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
          <Building2 className="w-5 h-5 text-red-600" />
          Organization Locations
        </h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Manage your District → Mandalam → Panchayat / Municipality → Area hierarchy.
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Creation Forms */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4 shadow-xs">
          <h3 className="text-sm font-bold text-slate-800">Add New Location Unit</h3>

          {user.role === 'super_admin' && (
            <form onSubmit={handleAddDistrict} className="flex gap-2">
              <input
                type="text"
                required
                value={districtName}
                onChange={(e) => setDistrictName(e.target.value)}
                placeholder="1. New District name..."
                className="flex-1 px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                District
              </button>
            </form>
          )}

          {(user.role === 'super_admin' || user.role === 'district_admin') && (
            <form onSubmit={handleAddMandalam} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
              <input
                type="text"
                required
                value={mandalamName}
                onChange={(e) => setMandalamName(e.target.value)}
                placeholder="2. New Mandalam name..."
                className={`${
                  user.role === 'super_admin' ? 'sm:col-span-6' : 'sm:col-span-9'
                } px-3 py-2 rounded-xl border border-slate-200 text-sm`}
              />
              {user.role === 'super_admin' && (
                <select
                  value={mandalamDistrictId}
                  onChange={(e) => setMandalamDistrictId(Number(e.target.value))}
                  className="sm:col-span-3 px-2.5 py-2 rounded-xl border border-slate-200 text-xs bg-white"
                >
                  {hierarchy.districts.length === 0 && <option value="">No districts</option>}
                  {hierarchy.districts.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              )}
              <button
                type="submit"
                disabled={user.role === 'super_admin' && hierarchy.districts.length === 0}
                className="sm:col-span-3 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                Mandalam
              </button>
            </form>
          )}

          {(user.role === 'super_admin' ||
            user.role === 'district_admin' ||
            user.role === 'mandalam_coord') && (
            <form onSubmit={handleAddPanchayat} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
              <input
                type="text"
                required
                value={panchayatName}
                onChange={(e) => setPanchayatName(e.target.value)}
                placeholder="3. New Panchayat / Municipality..."
                className="sm:col-span-5 px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
              <select
                value={panchayatType}
                onChange={(e) => setPanchayatType(e.target.value as UnitType)}
                className="sm:col-span-2 px-2 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              >
                <option value="Panchayat">Panchayat</option>
                <option value="Municipality">Municipality</option>
                <option value="Corporation">Corporation</option>
              </select>
              <select
                disabled={user.role === 'mandalam_coord'}
                value={panchayatMandalamId}
                onChange={(e) => setPanchayatMandalamId(Number(e.target.value))}
                className="sm:col-span-3 px-2 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-100"
              >
                {hierarchy.mandalams.length === 0 && <option value="">No mandalams</option>}
                {hierarchy.mandalams.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={hierarchy.mandalams.length === 0}
                className="sm:col-span-2 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                Add
              </button>
            </form>
          )}

          <form onSubmit={handleAddCity} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
            <input
              type="text"
              required
              value={cityName}
              onChange={(e) => setCityName(e.target.value)}
              placeholder="4. New Area name..."
              className="sm:col-span-6 px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
            <select
              disabled={user.role === 'panchayat_coord'}
              value={cityPanchayatId}
              onChange={(e) => setCityPanchayatId(Number(e.target.value))}
              className="sm:col-span-4 px-2.5 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-100"
            >
              {hierarchy.panchayats.length === 0 && <option value="">No panchayats</option>}
              {hierarchy.panchayats.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={hierarchy.panchayats.length === 0}
              className="sm:col-span-2 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              Area
            </button>
          </form>
        </div>

        {/* Tree View */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-3 max-h-[520px] overflow-y-auto">
          <h3 className="text-sm font-bold text-slate-800">Hierarchy Tree</h3>

          {hierarchy.districts.length === 0 ? (
            <p className="text-xs text-slate-400 py-8 text-center">
              No districts added yet. Start by adding your first District on the left.
            </p>
          ) : (
            hierarchy.districts.map((d) => {
              const dMandalams = hierarchy.mandalams.filter((m) => m.district_id === d.id);
              const dMandalamIds = new Set(dMandalams.map((m) => m.id));
              const dPanchayatIds = new Set(
                hierarchy.panchayats
                  .filter((p) => dMandalamIds.has(p.mandalam_id))
                  .map((p) => p.id),
              );
              const dDonorCount = hierarchy.cities
                .filter((c) => dPanchayatIds.has(c.panchayat_id))
                .reduce((sum, c) => sum + c.donor_count, 0);

              return (
                <div
                  key={d.id}
                  className="rounded-xl border border-slate-200 p-3.5 bg-slate-50/50 space-y-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-xs font-bold uppercase tracking-wider text-red-700">
                      {d.name} District
                    </div>
                    {user.role === 'super_admin' && (
                      <button
                        type="button"
                        onClick={() => handleDeleteDistrict(d.id, d.name, dDonorCount)}
                        title={`Delete ${d.name} District`}
                        className="p-1 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                  {dMandalams.length === 0 ? (
                    <p className="text-xs text-slate-400">No Mandalams added yet</p>
                  ) : (
                    dMandalams.map((m) => {
                      const mPanchayats = hierarchy.panchayats.filter(
                        (p) => p.mandalam_id === m.id,
                      );
                      const mPanchayatIds = new Set(mPanchayats.map((p) => p.id));
                      const mDonorCount = hierarchy.cities
                        .filter((c) => mPanchayatIds.has(c.panchayat_id))
                        .reduce((sum, c) => sum + c.donor_count, 0);

                      return (
                        <div key={m.id} className="pl-3 border-l-2 border-slate-300 space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <div className="text-xs font-bold text-slate-800">{m.name} Mandalam</div>
                            {(user.role === 'super_admin' || user.role === 'district_admin') && (
                              <button
                                type="button"
                                onClick={() => handleDeleteMandalam(m.id, m.name, mDonorCount)}
                                title={`Delete ${m.name} Mandalam`}
                                className="p-1 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </div>
                          {mPanchayats.length === 0 ? (
                            <p className="text-[11px] text-slate-400">No Panchayats added yet</p>
                          ) : (
                            mPanchayats.map((p) => {
                              const pCities = hierarchy.cities.filter(
                                (c) => c.panchayat_id === p.id,
                              );
                              const pDonorCount = pCities.reduce((sum, c) => sum + c.donor_count, 0);

                              return (
                                <div key={p.id} className="pl-3 border-l-2 border-red-200 space-y-1.5">
                                  <div className="flex items-center justify-between gap-2">
                                    <div className="text-xs font-semibold text-slate-700">
                                      {p.name}{' '}
                                      <span className="text-[10px] font-medium text-slate-400">
                                        ({p.unit_type})
                                      </span>
                                    </div>
                                    {(user.role === 'super_admin' ||
                                      user.role === 'district_admin' ||
                                      user.role === 'mandalam_coord') && (
                                      <button
                                        type="button"
                                        onClick={() => handleDeletePanchayat(p.id, p.name, pDonorCount)}
                                        title={`Delete ${p.name}`}
                                        className="p-1 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
                                      >
                                        <Trash2 className="w-3.5 h-3.5" />
                                      </button>
                                    )}
                                  </div>
                                  <div className="flex flex-wrap gap-1.5">
                                    {pCities.length === 0 ? (
                                      <span className="text-[11px] text-slate-400">
                                        No Areas
                                      </span>
                                    ) : (
                                      pCities.map((c) => (
                                        <span
                                          key={c.id}
                                          className="inline-flex items-center gap-1 pl-2.5 pr-1.5 py-1 rounded-lg bg-white border border-slate-200 text-xs text-slate-700"
                                        >
                                          <MapPin className="w-3 h-3 text-red-500" />
                                          {c.name}
                                          <span className="text-[10px] font-semibold text-slate-400 ml-0.5">
                                            ({c.donor_count})
                                          </span>
                                          {user.role !== 'city_coord' && (
                                            <button
                                              type="button"
                                              onClick={() =>
                                                handleDeleteCity(c.id, c.name, c.donor_count)
                                              }
                                              title={`Delete ${c.name}`}
                                              className="ml-0.5 p-0.5 rounded text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
                                            >
                                              <Trash2 className="w-3 h-3" />
                                            </button>
                                          )}
                                        </span>
                                      ))
                                    )}
                                  </div>
                                </div>
                              );
                            })
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
