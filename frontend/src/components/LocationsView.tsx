import React, { useEffect, useState } from 'react';
import { Building2, MapPin, Plus } from 'lucide-react';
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
    if (!mandalamDistrictId && hierarchy.districts[0]) {
      setMandalamDistrictId(user.scope.district_id ?? hierarchy.districts[0].id);
    }
    if (!panchayatMandalamId && hierarchy.mandalams[0]) {
      setPanchayatMandalamId(user.scope.mandalam_id ?? hierarchy.mandalams[0].id);
    }
    if (!cityPanchayatId && hierarchy.panchayats[0]) {
      setCityPanchayatId(user.scope.panchayat_id ?? hierarchy.panchayats[0].id);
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
              return (
                <div
                  key={d.id}
                  className="rounded-xl border border-slate-200 p-3.5 bg-slate-50/50 space-y-2.5"
                >
                  <div className="text-xs font-bold uppercase tracking-wider text-red-700">
                    {d.name} District
                  </div>
                  {dMandalams.length === 0 ? (
                    <p className="text-xs text-slate-400">No Mandalams added yet</p>
                  ) : (
                    dMandalams.map((m) => {
                      const mPanchayats = hierarchy.panchayats.filter(
                        (p) => p.mandalam_id === m.id,
                      );
                      return (
                        <div key={m.id} className="pl-3 border-l-2 border-slate-300 space-y-2">
                          <div className="text-xs font-bold text-slate-800">{m.name} Mandalam</div>
                          {mPanchayats.length === 0 ? (
                            <p className="text-[11px] text-slate-400">No Panchayats added yet</p>
                          ) : (
                            mPanchayats.map((p) => {
                              const pCities = hierarchy.cities.filter(
                                (c) => c.panchayat_id === p.id,
                              );
                              return (
                                <div key={p.id} className="pl-3 border-l-2 border-red-200 space-y-1.5">
                                  <div className="text-xs font-semibold text-slate-700">
                                    {p.name}{' '}
                                    <span className="text-[10px] font-medium text-slate-400">
                                      ({p.unit_type})
                                    </span>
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
                                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-xs text-slate-700"
                                        >
                                          <MapPin className="w-3 h-3 text-red-500" />
                                          {c.name}
                                          <span className="text-[10px] font-semibold text-slate-400 ml-0.5">
                                            ({c.donor_count})
                                          </span>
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
