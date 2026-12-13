import React, { useEffect, useMemo, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../api';
import {
  BLOOD_GROUPS,
  type BloodGroup,
  type Donor,
  type GenderType,
  type OrgHierarchy,
  type User,
} from '../types';

interface DonorModalProps {
  open: boolean;
  user: User;
  hierarchy: OrgHierarchy;
  editingDonor: Donor | null;
  onClose: () => void;
  onSaved: () => void;
}

export const DonorModal: React.FC<DonorModalProps> = ({
  open,
  user,
  hierarchy,
  editingDonor,
  onClose,
  onSaved,
}) => {
  const [fullName, setFullName] = useState('');
  const [bloodGroup, setBloodGroup] = useState<BloodGroup>('O+');
  const [phone, setPhone] = useState('');
  const [whatsapp, setWhatsapp] = useState('');
  const [dateOfBirth, setDateOfBirth] = useState('2000-01-01');
  const [gender, setGender] = useState<GenderType>('Male');
  const [houseName, setHouseName] = useState('');
  const [districtId, setDistrictId] = useState<number | ''>('');
  const [mandalamId, setMandalamId] = useState<number | ''>('');
  const [panchayatId, setPanchayatId] = useState<number | ''>('');
  const [cityId, setCityId] = useState<number | ''>('');
  const [addressNote, setAddressNote] = useState('');
  const [lastDonatedDate, setLastDonatedDate] = useState('');
  const [isAvailable, setIsAvailable] = useState(true);
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (editingDonor) {
      setFullName(editingDonor.full_name);
      setBloodGroup(editingDonor.blood_group);
      setPhone(editingDonor.phone);
      setWhatsapp(editingDonor.whatsapp || '');
      setDateOfBirth(editingDonor.date_of_birth || '2000-01-01');
      setGender(editingDonor.gender);
      setHouseName(editingDonor.house_name || '');
      setDistrictId(editingDonor.district_id);
      setMandalamId(editingDonor.mandalam_id);
      setPanchayatId(editingDonor.panchayat_id);
      setCityId(editingDonor.city_id);
      setAddressNote(editingDonor.address_note);
      setLastDonatedDate(editingDonor.last_donated_date || '');
      setIsAvailable(editingDonor.is_available);
      setNotes(editingDonor.notes);
    } else {
      setFullName('');
      setBloodGroup('O+');
      setPhone('');
      setWhatsapp('');
      setDateOfBirth('2000-01-01');
      setGender('Male');
      setHouseName('');
      const defaultDistrict = user.scope.district_id ?? hierarchy.districts[0]?.id ?? '';
      const defaultMandalam =
        user.scope.mandalam_id ??
        hierarchy.mandalams.find((m) => !defaultDistrict || m.district_id === defaultDistrict)?.id ??
        '';
      const defaultPanchayat =
        user.scope.panchayat_id ??
        hierarchy.panchayats.find((p) => !defaultMandalam || p.mandalam_id === defaultMandalam)?.id ??
        '';
      const defaultCity =
        user.scope.city_id ??
        hierarchy.cities.find((c) => !defaultPanchayat || c.panchayat_id === defaultPanchayat)?.id ??
        '';
      setDistrictId(defaultDistrict);
      setMandalamId(defaultMandalam);
      setPanchayatId(defaultPanchayat);
      setCityId(defaultCity);
      setAddressNote('');
      setLastDonatedDate('');
      setIsAvailable(true);
      setNotes('');
    }
  }, [open, editingDonor, user, hierarchy]);

  const filteredMandalams = useMemo(
    () => hierarchy.mandalams.filter((m) => !districtId || m.district_id === districtId),
    [hierarchy.mandalams, districtId],
  );

  const filteredPanchayats = useMemo(
    () => hierarchy.panchayats.filter((p) => !mandalamId || p.mandalam_id === mandalamId),
    [hierarchy.panchayats, mandalamId],
  );

  const filteredCities = useMemo(
    () => hierarchy.cities.filter((c) => !panchayatId || c.panchayat_id === panchayatId),
    [hierarchy.cities, panchayatId],
  );

  const calculatedAge = useMemo(() => {
    if (!dateOfBirth) return null;
    const dob = new Date(`${dateOfBirth}T00:00:00`);
    if (Number.isNaN(dob.getTime())) return null;
    const today = new Date();
    let years = today.getFullYear() - dob.getFullYear();
    const m = today.getMonth() - dob.getMonth();
    if (m < 0 || (m === 0 && today.getDate() < dob.getDate())) {
      years -= 1;
    }
    return years;
  }, [dateOfBirth]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cityId) {
      setError('Please select an Area');
      return;
    }
    if (calculatedAge === null || calculatedAge < 0 || calculatedAge > 100) {
      setError('Donor age calculated from Date of Birth must be between 0 and 100');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const payload = {
        full_name: fullName.trim(),
        blood_group: bloodGroup,
        phone: phone.trim(),
        whatsapp: whatsapp.trim() || undefined,
        date_of_birth: dateOfBirth,
        gender,
        house_name: houseName.trim(),
        city_id: Number(cityId),
        address_note: addressNote.trim(),
        last_donated_date: lastDonatedDate || null,
        is_available: isAvailable,
        notes: notes.trim(),
      };
      if (editingDonor) {
        await api.updateDonor(editingDonor.id, payload);
      } else {
        await api.createDonor(payload);
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save donor');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto shadow-xl border border-slate-200">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 sticky top-0 bg-white z-10">
          <h2 className="text-lg font-bold text-slate-900">
            {editingDonor ? 'Edit Blood Donor' : 'Register New Blood Donor'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Donor full name"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">House Name</label>
              <input
                type="text"
                value={houseName}
                onChange={(e) => setHouseName(e.target.value)}
                placeholder="e.g., Green Villa / House name"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Blood Group *</label>
              <select
                value={bloodGroup}
                onChange={(e) => setBloodGroup(e.target.value as BloodGroup)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:border-red-500"
              >
                {BLOOD_GROUPS.map((bg) => (
                  <option key={bg} value={bg}>
                    {bg}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-semibold text-slate-600">Date of Birth *</label>
                {calculatedAge !== null && (
                  <span
                    className={`text-[11px] font-semibold ${calculatedAge >= 0 && calculatedAge <= 100
                      ? 'text-emerald-700'
                      : 'text-red-600'
                      }`}
                  >
                    Age: {calculatedAge} yrs
                  </span>
                )}
              </div>
              <input
                type="date"
                required
                max={new Date().toISOString().split('T')[0]}
                value={dateOfBirth}
                onChange={(e) => setDateOfBirth(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Phone Number *</label>
              <input
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="9847000000"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                WhatsApp (optional)
              </label>
              <input
                type="tel"
                value={whatsapp}
                onChange={(e) => setWhatsapp(e.target.value)}
                placeholder="Same as phone if blank"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Gender</label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value as GenderType)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:border-red-500"
              >
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Last Donated Date</label>
              <input
                type="date"
                max={new Date().toISOString().split('T')[0]}
                value={lastDonatedDate}
                onChange={(e) => setLastDonatedDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
              />
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Location{hierarchy.district ? ` (${hierarchy.district.name} District)` : ''}
            </p>
            {user.role === 'city_coord' ? (
              <p className="text-sm font-medium text-slate-800">
                {user.scope.mandalam_name} → {user.scope.panchayat_name} →{' '}
                <span className="text-red-700 font-semibold">{user.scope.city_name}</span>
              </p>
            ) : hierarchy.cities.length === 0 ? (
              <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                No Areas exist yet. Add District → Mandalam → Panchayat → Area in the{' '}
                <span className="font-semibold">Locations</span> tab before registering a donor.
              </div>
            ) : (
              <div
                className={`grid grid-cols-1 ${
                  user.role === 'super_admin' ? 'sm:grid-cols-2' : 'sm:grid-cols-3'
                } gap-2.5`}
              >
                {user.role === 'super_admin' && (
                  <div>
                    <label className="block text-[11px] font-medium text-slate-500 mb-1">
                      District
                    </label>
                    <select
                      value={districtId}
                      onChange={(e) => {
                        const did = Number(e.target.value);
                        setDistrictId(did);
                        const firstM = hierarchy.mandalams.find((m) => m.district_id === did);
                        setMandalamId(firstM?.id ?? '');
                        const firstP = hierarchy.panchayats.find(
                          (p) => p.mandalam_id === firstM?.id,
                        );
                        setPanchayatId(firstP?.id ?? '');
                        const firstC = hierarchy.cities.find((c) => c.panchayat_id === firstP?.id);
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

                <div>
                  <label className="block text-[11px] font-medium text-slate-500 mb-1">Mandalam</label>
                  <select
                    disabled={user.role !== 'super_admin' && user.role !== 'district_admin'}
                    value={mandalamId}
                    onChange={(e) => {
                      const mid = Number(e.target.value);
                      setMandalamId(mid);
                      const firstP = hierarchy.panchayats.find((p) => p.mandalam_id === mid);
                      setPanchayatId(firstP?.id ?? '');
                      const firstC = hierarchy.cities.find((c) => c.panchayat_id === firstP?.id);
                      setCityId(firstC?.id ?? '');
                    }}
                    className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white disabled:bg-slate-100"
                  >
                    {filteredMandalams.length === 0 && <option value="">No mandalams</option>}
                    {filteredMandalams.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-slate-500 mb-1">Panchayat</label>
                  <select
                    disabled={user.role === 'panchayat_coord'}
                    value={panchayatId}
                    onChange={(e) => {
                      const pid = Number(e.target.value);
                      setPanchayatId(pid);
                      const firstC = hierarchy.cities.find((c) => c.panchayat_id === pid);
                      setCityId(firstC?.id ?? '');
                    }}
                    className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white disabled:bg-slate-100"
                  >
                    {filteredPanchayats.length === 0 && <option value="">No panchayats</option>}
                    {filteredPanchayats.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-slate-500 mb-1">Area *</label>
                  <select
                    required
                    value={cityId}
                    onChange={(e) => setCityId(Number(e.target.value))}
                    className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-xs bg-white"
                  >
                    {filteredCities.length === 0 && <option value="">No areas</option>}
                    {filteredCities.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Ward / Landmark Note
              </label>
              <input
                type="text"
                value={addressNote}
                onChange={(e) => setAddressNote(e.target.value)}
                placeholder="e.g., Ward 4, Near Civil Station"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 text-xs bg-white focus:outline-none focus:border-red-500"
              />
            </div>
          </div>

          {/* <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Coordinator Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Preferred call timing, medical notes, etc."
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={isAvailable}
              onChange={(e) => setIsAvailable(e.target.checked)}
              className="w-4 h-4 accent-red-600 rounded"
            />
            Donor is currently active and available for calls
          </label> */}

          {error && (
            <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3.5 py-2">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-medium text-slate-600 hover:bg-slate-50 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white text-sm font-semibold cursor-pointer"
            >
              {saving ? 'Saving...' : editingDonor ? 'Save Changes' : 'Register Donor'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
