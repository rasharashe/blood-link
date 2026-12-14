import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Pencil,
  Search,
  Shield,
  UserCheck,
  UserPlus,
  UserX,
  X,
} from 'lucide-react';
import { api } from '../api';
import {
  ROLE_LABELS,
  formatFullName,
  type ManageableRoleType,
  type OrgHierarchy,
  type User,
} from '../types';

interface UsersViewProps {
  user: User;
  hierarchy: OrgHierarchy;
  onGoToLocations: () => void;
}

export const UsersView: React.FC<UsersViewProps> = ({
  user,
  hierarchy,
  onGoToLocations,
}) => {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [filterRole, setFilterRole] = useState<string>('');
  const [filterDistrictId, setFilterDistrictId] = useState<number | ''>('');
  const [filterStatus, setFilterStatus] = useState<string>('');

  // Create / Edit modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<ManageableRoleType>('city_coord');
  const [districtId, setDistrictId] = useState<number | ''>('');
  const [mandalamId, setMandalamId] = useState<number | ''>('');
  const [panchayatId, setPanchayatId] = useState<number | ''>('');
  const [cityId, setCityId] = useState<number | ''>('');
  const [isActive, setIsActive] = useState(true);
  const [saving, setSaving] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const allowedRoles = useMemo<ManageableRoleType[]>(() => {
    if (user.role === 'super_admin') {
      return ['district_admin', 'mandalam_coord', 'panchayat_coord', 'city_coord'];
    }
    if (user.role === 'district_admin') {
      return ['mandalam_coord', 'panchayat_coord', 'city_coord'];
    }
    if (user.role === 'mandalam_coord') {
      return ['panchayat_coord', 'city_coord'];
    }
    return ['city_coord'];
  }, [user.role]);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listUsers({
        q: searchQuery,
        role: filterRole,
        district_id: filterDistrictId,
        is_active: filterStatus,
      });
      setUsers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load users');
    } finally {
      setLoading(false);
    }
  }, [searchQuery, filterRole, filterDistrictId, filterStatus]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const openCreateModal = () => {
    setEditingUser(null);
    setModalError(null);
    setFullName('');
    setUsername('');
    setPhone('');
    setPassword('');
    const defaultRole = allowedRoles[0];
    setRole(defaultRole);
    const dId = user.scope.district_id ?? hierarchy.districts[0]?.id ?? '';
    const mId =
      user.scope.mandalam_id ??
      hierarchy.mandalams.find((m) => !dId || m.district_id === dId)?.id ??
      '';
    const pId =
      user.scope.panchayat_id ??
      hierarchy.panchayats.find((p) => !mId || p.mandalam_id === mId)?.id ??
      '';
    const cId = hierarchy.cities.find((c) => !pId || c.panchayat_id === pId)?.id ?? '';
    setDistrictId(dId);
    setMandalamId(mId);
    setPanchayatId(pId);
    setCityId(cId);
    setIsActive(true);
    setModalOpen(true);
  };

  const openEditModal = (target: User) => {
    setEditingUser(target);
    setModalError(null);
    setFullName(target.full_name);
    setUsername(target.username);
    setPhone(target.phone);
    setPassword('');
    setRole(target.role as ManageableRoleType);
    const dId = target.scope.district_id ?? user.scope.district_id ?? hierarchy.districts[0]?.id ?? '';
    const mId =
      target.scope.mandalam_id ??
      hierarchy.mandalams.find((m) => !dId || m.district_id === dId)?.id ??
      '';
    const pId =
      target.scope.panchayat_id ??
      hierarchy.panchayats.find((p) => !mId || p.mandalam_id === mId)?.id ??
      '';
    const cId =
      target.scope.city_id ??
      hierarchy.cities.find((c) => !pId || c.panchayat_id === pId)?.id ??
      '';
    setDistrictId(dId);
    setMandalamId(mId);
    setPanchayatId(pId);
    setCityId(cId);
    setIsActive(target.is_active);
    setModalOpen(true);
  };

  const modalMandalams = useMemo(
    () => hierarchy.mandalams.filter((m) => !districtId || m.district_id === districtId),
    [hierarchy.mandalams, districtId],
  );

  const modalPanchayats = useMemo(
    () => hierarchy.panchayats.filter((p) => !mandalamId || p.mandalam_id === mandalamId),
    [hierarchy.panchayats, mandalamId],
  );

  const modalCities = useMemo(
    () => hierarchy.cities.filter((c) => !panchayatId || c.panchayat_id === panchayatId),
    [hierarchy.cities, panchayatId],
  );

  const handleSaveUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setModalError(null);

    if (role === 'district_admin' && !districtId) {
      setModalError('Please select a District (add one in Locations first if empty).');
      return;
    }
    if (role === 'mandalam_coord' && !mandalamId) {
      setModalError('Please select a Mandalam.');
      return;
    }
    if (role === 'panchayat_coord' && !panchayatId) {
      setModalError('Please select a Panchayat / Municipality.');
      return;
    }
    if (role === 'city_coord' && !cityId) {
      setModalError('Please select an Area.');
      return;
    }

    setSaving(true);
    try {
      if (editingUser) {
        await api.updateUser(editingUser.id, {
          full_name: fullName.trim(),
          username: username.trim().toLowerCase(),
          phone: phone.trim(),
          role,
          district_id: role === 'district_admin' ? Number(districtId) : undefined,
          mandalam_id: role === 'mandalam_coord' ? Number(mandalamId) : undefined,
          panchayat_id: role === 'panchayat_coord' ? Number(panchayatId) : undefined,
          city_id: role === 'city_coord' ? Number(cityId) : undefined,
          is_active: isActive,
          password: password.trim() ? password.trim() : undefined,
        });
      } else {
        await api.createUser({
          full_name: fullName.trim(),
          username: username.trim().toLowerCase(),
          phone: phone.trim(),
          password,
          role,
          district_id: role === 'district_admin' ? Number(districtId) : undefined,
          mandalam_id: role === 'mandalam_coord' ? Number(mandalamId) : undefined,
          panchayat_id: role === 'panchayat_coord' ? Number(panchayatId) : undefined,
          city_id: role === 'city_coord' ? Number(cityId) : undefined,
        });
      }
      setModalOpen(false);
      await loadUsers();
    } catch (err) {
      setModalError(err instanceof Error ? err.message : 'Failed to save user');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async (target: User) => {
    try {
      await api.updateUserStatus(target.id, !target.is_active);
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update user status');
    }
  };

  const formatScope = (u: User) => {
    const parts = [];
    if (u.scope.district_name) parts.push(u.scope.district_name);
    if (u.scope.mandalam_name) parts.push(u.scope.mandalam_name);
    if (u.scope.panchayat_name) parts.push(u.scope.panchayat_name);
    if (u.scope.city_name) parts.push(u.scope.city_name);
    return parts.join(' → ') || 'Global';
  };

  const activeCount = users.filter((u) => u.is_active).length;
  const disabledCount = users.length - activeCount;

  return (
    <div className="space-y-5">
      {/* Header + Stats */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <Shield className="w-5 h-5 text-red-600" />
            User Management
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Create, view, and update admins and coordinators under your scope.
          </p>
        </div>

        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold shadow-xs shadow-red-600/20 cursor-pointer"
        >
          <UserPlus className="w-4 h-4" />
          Add User
        </button>
      </div>

      {hierarchy.districts.length === 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-amber-900">
            <p className="font-bold">No Locations Created Yet</p>
            <p className="mt-0.5 text-amber-800">
              Create your first District, Mandalam, Panchayat, and Area in Locations before assigning user accounts.
            </p>
          </div>
          <button
            type="button"
            onClick={onGoToLocations}
            className="px-3.5 py-2 rounded-xl bg-amber-900 text-white text-xs font-semibold cursor-pointer"
          >
            Go to Locations
          </button>
        </div>
      )}

      <div className="grid grid-cols-3 gap-3.5">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Total Users in Scope</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{users.length}</p>
        </div>
        <div className="bg-white rounded-2xl border border-emerald-200 p-4 shadow-xs">
          <p className="text-xs font-medium text-emerald-700">Active</p>
          <p className="text-2xl font-bold text-emerald-700 mt-1">{activeCount}</p>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Disabled</p>
          <p className="text-2xl font-bold text-slate-600 mt-1">{disabledCount}</p>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search name, username, or phone..."
            className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
          />
        </div>

        <select
          value={filterRole}
          onChange={(e) => setFilterRole(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
        >
          <option value="">All Roles</option>
          {allowedRoles.map((r) => (
            <option key={r} value={r}>
              {ROLE_LABELS[r]}
            </option>
          ))}
        </select>

        {user.role === 'super_admin' && (
          <select
            value={filterDistrictId}
            onChange={(e) =>
              setFilterDistrictId(e.target.value ? Number(e.target.value) : '')
            }
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
          >
            <option value="">All Districts</option>
            {hierarchy.districts.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        )}

        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
        >
          <option value="">All Status</option>
          <option value="true">Active Only</option>
          <option value="false">Disabled Only</option>
        </select>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
          {error}
        </div>
      )}

      {/* Users Table / List */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-400">Loading users...</div>
        ) : users.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <Shield className="w-8 h-8 text-slate-300 mx-auto" />
            <p className="text-sm font-semibold text-slate-700">No users found</p>
            <p className="text-xs text-slate-400">
              Click &quot;Add User&quot; to create a District Admin or Coordinator account.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">User</th>
                  <th className="py-3 px-4">Role</th>
                  <th className="py-3 px-4">Assigned Scope</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/60">
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{formatFullName(u.full_name)}</div>
                      <div className="text-xs text-slate-500">
                        @{u.username} · {u.phone}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="inline-flex text-[11px] font-semibold px-2.5 py-1 rounded-full bg-rose-50 text-red-700 border border-red-200">
                        {ROLE_LABELS[u.role]}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600">{formatScope(u)}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                          u.is_active
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-slate-100 text-slate-500 border-slate-200'
                        }`}
                      >
                        {u.is_active ? (
                          <>
                            <UserCheck className="w-3 h-3" /> Active
                          </>
                        ) : (
                          <>
                            <UserX className="w-3 h-3" /> Disabled
                          </>
                        )}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => openEditModal(u)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleToggleStatus(u)}
                          className={`px-2.5 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer ${
                            u.is_active
                              ? 'border-slate-200 text-slate-600 hover:bg-slate-100'
                              : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                          }`}
                        >
                          {u.is_active ? 'Disable' : 'Enable'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create / Edit User Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto shadow-xl border border-slate-200">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 sticky top-0 bg-white z-10">
              <h3 className="text-base font-bold text-slate-900">
                {editingUser ? `Edit User (@${editingUser.username})` : 'Create New User'}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveUser} className="p-5 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Full Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Coordinator full name"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Phone Number *
                  </label>
                  <input
                    type="tel"
                    required
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="9847000000"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Username *
                  </label>
                  <input
                    type="text"
                    required
                    pattern="^[a-zA-Z0-9_.-]+$"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="e.g. dist_malappuram"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    {editingUser ? 'New Password (optional)' : 'Password *'}
                  </label>
                  <input
                    type="password"
                    required={!editingUser}
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={editingUser ? 'Leave blank to keep current' : 'Min 6 characters'}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Role *</label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value as ManageableRoleType)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
                  >
                    {allowedRoles.map((r) => (
                      <option key={r} value={r}>
                        {ROLE_LABELS[r]}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Cascading Location Scope Pickers */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {user.role === 'super_admin' && (
                    <div>
                      <label className="block text-[11px] font-medium text-slate-500 mb-1">
                        District *
                      </label>
                      <select
                        value={districtId}
                        onChange={(e) => {
                          const dId = Number(e.target.value);
                          setDistrictId(dId);
                          const firstM = hierarchy.mandalams.find((m) => m.district_id === dId);
                          setMandalamId(firstM?.id ?? '');
                          const firstP = hierarchy.panchayats.find(
                            (p) => p.mandalam_id === firstM?.id,
                          );
                          setPanchayatId(firstP?.id ?? '');
                          const firstC = hierarchy.cities.find(
                            (c) => c.panchayat_id === firstP?.id,
                          );
                          setCityId(firstC?.id ?? '');
                        }}
                        className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white"
                      >
                        {hierarchy.districts.length === 0 && <option value="">No districts</option>}
                        {hierarchy.districts.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {role !== 'district_admin' && (
                    <div>
                      <label className="block text-[11px] font-medium text-slate-500 mb-1">
                        Mandalam *
                      </label>
                      <select
                        disabled={user.role === 'mandalam_coord' || user.role === 'panchayat_coord'}
                        value={mandalamId}
                        onChange={(e) => {
                          const mId = Number(e.target.value);
                          setMandalamId(mId);
                          const firstP = hierarchy.panchayats.find((p) => p.mandalam_id === mId);
                          setPanchayatId(firstP?.id ?? '');
                          const firstC = hierarchy.cities.find(
                            (c) => c.panchayat_id === firstP?.id,
                          );
                          setCityId(firstC?.id ?? '');
                        }}
                        className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white disabled:bg-slate-100"
                      >
                        {modalMandalams.length === 0 && <option value="">No mandalams</option>}
                        {modalMandalams.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {(role === 'panchayat_coord' || role === 'city_coord') && (
                    <div>
                      <label className="block text-[11px] font-medium text-slate-500 mb-1">
                        Panchayat / Municipality *
                      </label>
                      <select
                        disabled={user.role === 'panchayat_coord'}
                        value={panchayatId}
                        onChange={(e) => {
                          const pId = Number(e.target.value);
                          setPanchayatId(pId);
                          const firstC = hierarchy.cities.find((c) => c.panchayat_id === pId);
                          setCityId(firstC?.id ?? '');
                        }}
                        className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white disabled:bg-slate-100"
                      >
                        {modalPanchayats.length === 0 && <option value="">No panchayats</option>}
                        {modalPanchayats.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {role === 'city_coord' && (
                    <div>
                      <label className="block text-[11px] font-medium text-slate-500 mb-1">
                        Area *
                      </label>
                      <select
                        value={cityId}
                        onChange={(e) => setCityId(Number(e.target.value))}
                        className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white"
                      >
                        {modalCities.length === 0 && <option value="">No areas</option>}
                        {modalCities.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
              </div>

              {editingUser && (
                <label className="flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isActive}
                    onChange={(e) => setIsActive(e.target.checked)}
                    className="w-4 h-4 accent-red-600 rounded"
                  />
                  Account Active (allow login)
                </label>
              )}

              {modalError && (
                <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3.5 py-2">
                  {modalError}
                </div>
              )}

              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-medium text-slate-600 hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white text-sm font-semibold cursor-pointer"
                >
                  {saving ? 'Saving...' : editingUser ? 'Update User' : 'Create User'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
