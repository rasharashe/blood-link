import React, { useEffect, useMemo, useState } from 'react';
import { Building2, MapPin, Plus, Shield, UserCheck, UserPlus, UserX } from 'lucide-react';
import { api } from '../api';
import { ROLE_LABELS, type OrgHierarchy, type UnitType, type User } from '../types';

interface OrgAndTeamViewProps {
  user: User;
  hierarchy: OrgHierarchy;
  onRefresh: () => void;
}

export const OrgAndTeamView: React.FC<OrgAndTeamViewProps> = ({
  user,
  hierarchy,
  onRefresh,
}) => {
  const [coordinators, setCoordinators] = useState<User[]>([]);
  const [loadingCoords, setLoadingCoords] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add org unit states
  const [mandalamName, setMandalamName] = useState('');
  const [panchayatName, setPanchayatName] = useState('');
  const [panchayatType, setPanchayatType] = useState<UnitType>('Panchayat');
  const [panchayatMandalamId, setPanchayatMandalamId] = useState<number | ''>(
    user.scope.mandalam_id ?? hierarchy.mandalams[0]?.id ?? '',
  );
  const [cityName, setCityName] = useState('');
  const [cityPanchayatId, setCityPanchayatId] = useState<number | ''>(
    user.scope.panchayat_id ?? hierarchy.panchayats[0]?.id ?? '',
  );

  // Add coordinator form
  const allowedNewRoles = useMemo(() => {
    if (user.role === 'district_admin') return ['mandalam_coord', 'panchayat_coord', 'city_coord'] as const;
    if (user.role === 'mandalam_coord') return ['panchayat_coord', 'city_coord'] as const;
    return ['city_coord'] as const;
  }, [user.role]);

  const [coordRole, setCoordRole] = useState<'mandalam_coord' | 'panchayat_coord' | 'city_coord'>(
    allowedNewRoles[allowedNewRoles.length - 1],
  );
  const [coordName, setCoordName] = useState('');
  const [coordUsername, setCoordUsername] = useState('');
  const [coordPhone, setCoordPhone] = useState('');
  const [coordPassword, setCoordPassword] = useState('');
  const [coordMandalamId, setCoordMandalamId] = useState<number | ''>(
    user.scope.mandalam_id ?? hierarchy.mandalams[0]?.id ?? '',
  );
  const [coordPanchayatId, setCoordPanchayatId] = useState<number | ''>(
    user.scope.panchayat_id ?? hierarchy.panchayats[0]?.id ?? '',
  );
  const [coordCityId, setCoordCityId] = useState<number | ''>(hierarchy.cities[0]?.id ?? '');
  const [submitting, setSubmitting] = useState(false);

  const loadCoordinators = async () => {
    setLoadingCoords(true);
    try {
      const list = await api.listCoordinators();
      setCoordinators(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load coordinators');
    } finally {
      setLoadingCoords(false);
    }
  };

  useEffect(() => {
    loadCoordinators();
  }, []);

  useEffect(() => {
    if (!panchayatMandalamId && hierarchy.mandalams[0]) {
      setPanchayatMandalamId(user.scope.mandalam_id ?? hierarchy.mandalams[0].id);
    }
    if (!cityPanchayatId && hierarchy.panchayats[0]) {
      setCityPanchayatId(user.scope.panchayat_id ?? hierarchy.panchayats[0].id);
    }
    if (!coordCityId && hierarchy.cities[0]) {
      setCoordCityId(hierarchy.cities[0].id);
    }
  }, [hierarchy, user.scope, panchayatMandalamId, cityPanchayatId, coordCityId]);

  const handleAddMandalam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mandalamName.trim()) return;
    setError(null);
    try {
      await api.createMandalam(mandalamName.trim());
      setMandalamName('');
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
      await api.createPanchayat(panchayatName.trim(), panchayatType, Number(panchayatMandalamId));
      setPanchayatName('');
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
      setError(err instanceof Error ? err.message : 'Could not add City/Area');
    }
  };

  const handleAddCoordinator = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.createCoordinator({
        full_name: coordName.trim(),
        username: coordUsername.trim().toLowerCase(),
        phone: coordPhone.trim(),
        password: coordPassword,
        role: coordRole,
        mandalam_id: coordRole === 'mandalam_coord' ? Number(coordMandalamId) : undefined,
        panchayat_id: coordRole === 'panchayat_coord' ? Number(coordPanchayatId) : undefined,
        city_id: coordRole === 'city_coord' ? Number(coordCityId) : undefined,
      });
      setCoordName('');
      setCoordUsername('');
      setCoordPhone('');
      setCoordPassword('');
      await loadCoordinators();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create coordinator');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleCoord = async (coord: User) => {
    try {
      await api.updateCoordinatorStatus(coord.id, !coord.is_active);
      await loadCoordinators();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update coordinator');
    }
  };

  const scopeLabel = (c: User) => {
    if (c.role === 'city_coord') return `${c.scope.city_name} (${c.scope.panchayat_name})`;
    if (c.role === 'panchayat_coord') return `${c.scope.panchayat_name} (${c.scope.mandalam_name})`;
    if (c.role === 'mandalam_coord') return `${c.scope.mandalam_name} Mandalam`;
    return `${c.scope.district_name} District`;
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Organization Hierarchy & Unit Creation */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-5 shadow-xs">
          <div className="flex items-center gap-2">
            <Building2 className="w-5 h-5 text-red-600" />
            <h2 className="text-base font-bold text-slate-900">Organization Units</h2>
          </div>

          <div className="space-y-3">
            {user.role === 'district_admin' && (
              <form onSubmit={handleAddMandalam} className="flex gap-2">
                <input
                  type="text"
                  required
                  value={mandalamName}
                  onChange={(e) => setMandalamName(e.target.value)}
                  placeholder="New Mandalam name..."
                  className="flex-1 px-3 py-2 rounded-xl border border-slate-200 text-sm"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer"
                >
                  <Plus className="w-4 h-4" />
                  Mandalam
                </button>
              </form>
            )}

            {(user.role === 'district_admin' || user.role === 'mandalam_coord') && (
              <form onSubmit={handleAddPanchayat} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
                <input
                  type="text"
                  required
                  value={panchayatName}
                  onChange={(e) => setPanchayatName(e.target.value)}
                  placeholder="New Panchayat / Municipality..."
                  className="sm:col-span-5 px-3 py-2 rounded-xl border border-slate-200 text-sm"
                />
                <select
                  value={panchayatType}
                  onChange={(e) => setPanchayatType(e.target.value as UnitType)}
                  className="sm:col-span-3 px-2.5 py-2 rounded-xl border border-slate-200 text-xs bg-white"
                >
                  <option value="Panchayat">Panchayat</option>
                  <option value="Municipality">Municipality</option>
                  <option value="Corporation">Corporation</option>
                </select>
                <select
                  disabled={user.role === 'mandalam_coord'}
                  value={panchayatMandalamId}
                  onChange={(e) => setPanchayatMandalamId(Number(e.target.value))}
                  className="sm:col-span-2 px-2 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-100"
                >
                  {hierarchy.mandalams.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="sm:col-span-2 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer"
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
                placeholder="New City / Area name..."
                className="sm:col-span-6 px-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
              <select
                disabled={user.role === 'panchayat_coord'}
                value={cityPanchayatId}
                onChange={(e) => setCityPanchayatId(Number(e.target.value))}
                className="sm:col-span-4 px-2.5 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-100"
              >
                {hierarchy.panchayats.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="sm:col-span-2 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                City
              </button>
            </form>
          </div>

          <div className="space-y-3 pt-2 border-t border-slate-100 max-h-96 overflow-y-auto pr-1">
            {hierarchy.mandalams.map((m) => {
              const mPanchayats = hierarchy.panchayats.filter((p) => p.mandalam_id === m.id);
              return (
                <div key={m.id} className="rounded-xl border border-slate-200/80 p-3 bg-slate-50/50 space-y-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    {m.name} Mandalam
                  </div>
                  {mPanchayats.length === 0 ? (
                    <p className="text-xs text-slate-400">No Panchayats added yet</p>
                  ) : (
                    mPanchayats.map((p) => {
                      const pCities = hierarchy.cities.filter((c) => c.panchayat_id === p.id);
                      return (
                        <div key={p.id} className="pl-3 border-l-2 border-red-200 space-y-1.5">
                          <div className="text-xs font-semibold text-slate-800">
                            {p.name}{' '}
                            <span className="text-[10px] font-medium text-slate-400">
                              ({p.unit_type})
                            </span>
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {pCities.length === 0 ? (
                              <span className="text-[11px] text-slate-400">No Cities/Areas</span>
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
            })}
          </div>
        </div>

        {/* Coordinators Management */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-5 shadow-xs">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-red-600" />
            <h2 className="text-base font-bold text-slate-900">Authorized Coordinators</h2>
          </div>

          <form
            onSubmit={handleAddCoordinator}
            className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3"
          >
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
              <UserPlus className="w-4 h-4 text-red-600" />
              Add Coordinator Below Your Level
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <input
                type="text"
                required
                value={coordName}
                onChange={(e) => setCoordName(e.target.value)}
                placeholder="Full Name"
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              />
              <input
                type="tel"
                required
                value={coordPhone}
                onChange={(e) => setCoordPhone(e.target.value)}
                placeholder="Phone Number"
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              />
              <input
                type="text"
                required
                pattern="^[a-zA-Z0-9_.-]+$"
                value={coordUsername}
                onChange={(e) => setCoordUsername(e.target.value)}
                placeholder="Username (letters/numbers)"
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              />
              <input
                type="password"
                required
                minLength={6}
                value={coordPassword}
                onChange={(e) => setCoordPassword(e.target.value)}
                placeholder="Password (min 6 chars)"
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              />

              <select
                value={coordRole}
                onChange={(e) =>
                  setCoordRole(e.target.value as 'mandalam_coord' | 'panchayat_coord' | 'city_coord')
                }
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
              >
                {allowedNewRoles.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>

              {coordRole === 'mandalam_coord' && (
                <select
                  value={coordMandalamId}
                  onChange={(e) => setCoordMandalamId(Number(e.target.value))}
                  className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
                >
                  {hierarchy.mandalams.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} Mandalam
                    </option>
                  ))}
                </select>
              )}

              {coordRole === 'panchayat_coord' && (
                <select
                  value={coordPanchayatId}
                  onChange={(e) => setCoordPanchayatId(Number(e.target.value))}
                  className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
                >
                  {hierarchy.panchayats.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              )}

              {coordRole === 'city_coord' && (
                <select
                  value={coordCityId}
                  onChange={(e) => setCoordCityId(Number(e.target.value))}
                  className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
                >
                  {hierarchy.cities.map((c) => {
                    const p = hierarchy.panchayats.find((x) => x.id === c.panchayat_id);
                    return (
                      <option key={c.id} value={c.id}>
                        {c.name} ({p?.name})
                      </option>
                    );
                  })}
                </select>
              )}
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white text-xs font-semibold cursor-pointer"
            >
              {submitting ? 'Creating Account...' : 'Create Coordinator Account'}
            </button>
          </form>

          <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
            {loadingCoords ? (
              <p className="text-xs text-slate-400 py-4 text-center">Loading coordinators...</p>
            ) : coordinators.length === 0 ? (
              <p className="text-xs text-slate-400 py-4 text-center">
                No coordinators created under your scope yet.
              </p>
            ) : (
              coordinators.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between gap-3 p-3 rounded-xl border border-slate-200/80 bg-white"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-slate-900 truncate">
                        {c.full_name}
                      </span>
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-rose-50 text-red-700 border border-red-200">
                        {ROLE_LABELS[c.role]}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5 truncate">
                      @{c.username} · {c.phone} · {scopeLabel(c)}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleToggleCoord(c)}
                    className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                      c.is_active
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                        : 'bg-slate-100 text-slate-500 border-slate-200 hover:bg-slate-200'
                    }`}
                  >
                    {c.is_active ? (
                      <>
                        <UserCheck className="w-3.5 h-3.5" /> Active
                      </>
                    ) : (
                      <>
                        <UserX className="w-3.5 h-3.5" /> Disabled
                      </>
                    )}
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
