import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Building2,
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  Droplets,
  FileSpreadsheet,
  KeyRound,
  LayoutGrid,
  LogOut,
  MapPin,
  Plus,
  Search,
  Shield,
  User as UserIcon,
  Users,
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api';
import { ChangePasswordModal } from './components/ChangePasswordModal';
import { CitySnapshotModal } from './components/CitySnapshotModal';
import { DonorCard } from './components/DonorCard';
import { DonorModal } from './components/DonorModal';
import { ImportDonorsModal } from './components/ImportDonorsModal';
import { LocationsView } from './components/LocationsView';
import { LoginView } from './components/LoginView';
import { UsersView } from './components/UsersView';
import {
  BLOOD_GROUPS,
  ROLE_LABELS,
  formatFullName,
  type BloodGroup,
  type Donor,
  type DonorStats,
  type OrgHierarchy,
  type User,
} from './types';

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [activeTab, setActiveTab] = useState<'donors' | 'users' | 'locations'>('donors');

  const [hierarchy, setHierarchy] = useState<OrgHierarchy | null>(null);
  const [donors, setDonors] = useState<Donor[]>([]);
  const [stats, setStats] = useState<DonorStats | null>(null);
  const [loadingData, setLoadingData] = useState(false);

  // Search & Filters
  const [selectedBg, setSelectedBg] = useState<BloodGroup | ''>('');
  const [includeCompatible, setIncludeCompatible] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterDistrictId, setFilterDistrictId] = useState<number | ''>('');
  const [filterMandalamId, setFilterMandalamId] = useState<number | ''>('');
  const [filterPanchayatId, setFilterPanchayatId] = useState<number | ''>('');
  const [filterCityId, setFilterCityId] = useState<number | ''>('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(24);
  const [totalDonorsCount, setTotalDonorsCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const donorListTopRef = useRef<HTMLDivElement | null>(null);

  // Modals & UI feedback
  const [donorModalOpen, setDonorModalOpen] = useState(false);
  const [importModalOpen, setImportModalOpen] = useState(false);
  const [citySnapshotOpen, setCitySnapshotOpen] = useState(false);
  const [editingDonor, setEditingDonor] = useState<Donor | null>(null);
  const [passwordModalOpen, setPasswordModalOpen] = useState(false);
  const [copiedToast, setCopiedToast] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setAuthChecking(false));
  }, []);

  const loadHierarchy = useCallback(async () => {
    const h = await api.getHierarchy();
    setHierarchy(h);
  }, []);

  const loadStats = useCallback(async () => {
    if (!user) return;
    try {
      const statData = await api.donorStats({
        district_id: filterDistrictId,
        mandalam_id: filterMandalamId,
        panchayat_id: filterPanchayatId,
        city_id: filterCityId,
      });
      setStats(statData);
    } catch {
      // ignore if stats fail independently; donor list surfaces errors
    }
  }, [user, filterDistrictId, filterMandalamId, filterPanchayatId, filterCityId]);

  const loadDonors = useCallback(async () => {
    if (!user) return;
    setLoadingData(true);
    setBannerError(null);
    try {
      const pageData = await api.listDonorsPage({
        blood_group: selectedBg,
        include_compatible: includeCompatible && Boolean(selectedBg),
        q: searchQuery,
        district_id: filterDistrictId,
        mandalam_id: filterMandalamId,
        panchayat_id: filterPanchayatId,
        city_id: filterCityId,
        page,
        page_size: pageSize,
      });
      setDonors(pageData.items);
      setTotalDonorsCount(pageData.total);
      setTotalPages(pageData.total_pages);
      if (pageData.page !== page) {
        setPage(pageData.page);
      }
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Failed to load donors');
    } finally {
      setLoadingData(false);
    }
  }, [
    user,
    selectedBg,
    includeCompatible,
    searchQuery,
    filterDistrictId,
    filterMandalamId,
    filterPanchayatId,
    filterCityId,
    page,
    pageSize,
  ]);

  const loadDonorsAndStats = useCallback(async () => {
    await Promise.all([loadDonors(), loadStats()]);
  }, [loadDonors, loadStats]);

  useEffect(() => {
    if (!user) return;
    loadHierarchy();
  }, [user, loadHierarchy]);

  useEffect(() => {
    if (!user) return;
    loadStats();
  }, [user, loadStats]);

  useEffect(() => {
    if (!user) return;
    loadDonors();
  }, [user, loadDonors]);

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setHierarchy(null);
    setDonors([]);
    setStats(null);
    setFilterDistrictId('');
    setFilterMandalamId('');
    setFilterPanchayatId('');
    setFilterCityId('');
    setSelectedBg('');
    setSearchQuery('');
    setPage(1);
    setTotalDonorsCount(0);
    setTotalPages(1);
    setActiveTab('donors');
  };

  const filteredMandalams = useMemo(() => {
    if (!hierarchy) return [];
    return hierarchy.mandalams.filter(
      (m) => !filterDistrictId || m.district_id === filterDistrictId,
    );
  }, [hierarchy, filterDistrictId]);

  const filteredPanchayats = useMemo(() => {
    if (!hierarchy) return [];
    const allowedMandalamIds = new Set(filteredMandalams.map((m) => m.id));
    return hierarchy.panchayats.filter((p) =>
      filterMandalamId ? p.mandalam_id === filterMandalamId : allowedMandalamIds.has(p.mandalam_id),
    );
  }, [hierarchy, filteredMandalams, filterMandalamId]);

  const filteredCities = useMemo(() => {
    if (!hierarchy) return [];
    const allowedPanchayatIds = new Set(filteredPanchayats.map((p) => p.id));
    return hierarchy.cities.filter((c) =>
      filterPanchayatId ? c.panchayat_id === filterPanchayatId : allowedPanchayatIds.has(c.panchayat_id),
    );
  }, [hierarchy, filteredPanchayats, filterPanchayatId]);

  const scopeBreadcrumb = useMemo(() => {
    if (!user) return '';
    if (user.role === 'super_admin') {
      return 'All Districts (Super Admin)';
    }
    const parts = [user.scope.district_name].filter(Boolean) as string[];
    if (user.scope.mandalam_name) parts.push(user.scope.mandalam_name);
    if (user.scope.panchayat_name) parts.push(user.scope.panchayat_name);
    if (user.scope.city_name) parts.push(user.scope.city_name);
    return parts.join(' → ') || 'Global';
  }, [user]);

  const handleCopyAvailableList = async () => {
    if (!user) return;
    const targetAreas =
      user.role === 'city_coord'
        ? [
            {
              name: user.scope.city_name || 'My Area',
              donor_count: stats?.total_donors ?? donors.length,
            },
          ]
        : filterCityId
          ? filteredCities.filter((c) => c.id === filterCityId)
          : filteredCities;

    if (targetAreas.length === 0) return;

    const lines = targetAreas.map((area) => `${area.name}: ${area.donor_count}`);
    await navigator.clipboard.writeText(lines.join('\n'));
    setCopiedToast(true);
    setTimeout(() => setCopiedToast(false), 2000);
  };

  const lowBloodGroups = useMemo(() => {
    if (!stats) return [];
    return BLOOD_GROUPS.map((bg) => ({
      bg,
      total: stats.by_blood_group[bg]?.total ?? 0,
    }))
      .sort((a, b) => a.total - b.total)
      .slice(0, 3);
  }, [stats]);

  const negativeStats = useMemo(() => {
    if (!stats) return { total: 0, breakdown: [] as Array<{ bg: BloodGroup; total: number }> };
    const negGroups: BloodGroup[] = ['O-', 'A-', 'B-', 'AB-'];
    const breakdown = negGroups.map((bg) => ({
      bg,
      total: stats.by_blood_group[bg]?.total ?? 0,
    }));
    return {
      total: breakdown.reduce((sum, item) => sum + item.total, 0),
      breakdown,
    };
  }, [stats]);

  const areaCoverage = useMemo(() => {
    const activeAreas = filterCityId
      ? filteredCities.filter((c) => c.id === filterCityId)
      : filteredCities;
    const totalAreas = activeAreas.length;
    const coveredAreas = activeAreas.filter((c) => c.donor_count > 0).length;
    const topArea = [...activeAreas].sort((a, b) => b.donor_count - a.donor_count)[0];
    return { totalAreas, coveredAreas, topArea };
  }, [filteredCities, filterCityId]);

  const handleDeleteDonor = async (donor: Donor) => {
    if (!window.confirm(`Remove ${donor.full_name} (${donor.blood_group}) from registry?`)) {
      return;
    }
    await api.deleteDonor(donor.id);
    await loadDonorsAndStats();
    await loadHierarchy();
  };

  if (authChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-500 text-sm">
        Loading BloodLink...
      </div>
    );
  }

  if (!user) {
    return <LoginView onSuccess={(loggedInUser) => setUser(loggedInUser)} />;
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 py-2.5 sm:py-3 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5 lg:gap-4">
          <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
            <div className="w-9 h-9 sm:w-10 sm:h-10 shrink-0 rounded-xl bg-red-600 text-white flex items-center justify-center shadow-xs shadow-red-600/25">
              <Droplets className="w-5 h-5" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                <h1 className="text-base font-bold text-slate-900 leading-none">BloodLink</h1>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-rose-50 text-red-700 border border-red-200 whitespace-nowrap">
                  {ROLE_LABELS[user.role]}
                </span>
              </div>
              <p className="text-xs text-slate-500 mt-1 flex items-center gap-1 min-w-0">
                <MapPin className="w-3 h-3 text-red-500 shrink-0" />
                <span className="truncate">{scopeBreadcrumb}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-col-reverse lg:flex-row lg:items-center gap-2 lg:gap-3 min-w-0">
            {user.role !== 'city_coord' && (
              <div className="grid grid-cols-3 lg:inline-flex rounded-xl bg-slate-100 p-1 w-full lg:w-auto">
                <button
                  type="button"
                  onClick={() => setActiveTab('donors')}
                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    activeTab === 'donors'
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Users className="w-3.5 h-3.5 shrink-0" />
                  <span>Donors</span>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab('users')}
                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    activeTab === 'users'
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Shield className="w-3.5 h-3.5 shrink-0" />
                  <span>Users</span>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab('locations')}
                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    activeTab === 'locations'
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Building2 className="w-3.5 h-3.5 shrink-0" />
                  <span>Locations</span>
                </button>
              </div>
            )}

            <div className="flex items-center justify-between lg:justify-end gap-2 w-full lg:w-auto min-w-0">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-slate-100 border border-slate-200/80 text-xs text-slate-700 min-w-0 flex-1 lg:flex-initial">
                <UserIcon className="w-3.5 h-3.5 text-red-600 shrink-0" />
                <span className="font-semibold text-slate-900 truncate lg:max-w-[140px]">
                  {formatFullName(user.full_name)}
                </span>
                <span className="text-slate-400 truncate text-[11px]">@{user.username}</span>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => setPasswordModalOpen(true)}
                  title="Change Password"
                  aria-label="Change Password"
                  className="p-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 cursor-pointer"
                >
                  <KeyRound className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={handleLogout}
                  title="Sign Out"
                  aria-label="Sign Out"
                  className="inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer whitespace-nowrap"
                >
                  <LogOut className="w-3.5 h-3.5 shrink-0" />
                  <span>Sign Out</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {bannerError && (
          <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
            {bannerError}
          </div>
        )}

        {activeTab === 'users' && hierarchy && user.role !== 'city_coord' ? (
          <UsersView
            user={user}
            hierarchy={hierarchy}
            onGoToLocations={() => setActiveTab('locations')}
          />
        ) : activeTab === 'locations' && hierarchy && user.role !== 'city_coord' ? (
          <LocationsView
            user={user}
            hierarchy={hierarchy}
            onRefresh={async () => {
              await loadHierarchy();
              await loadDonorsAndStats();
            }}
          />
        ) : (
          <>
            {hierarchy && hierarchy.cities.length === 0 && user.role !== 'city_coord' && (
              <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs text-amber-900">
                  <p className="font-bold">Initial Setup Needed</p>
                  <p className="mt-0.5 text-amber-800">
                    Start by adding District, Mandalam, Panchayat & Area units in Locations, then create admins & coordinators in Users.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setActiveTab('locations')}
                    className="px-3.5 py-2 rounded-xl bg-amber-900 text-white text-xs font-semibold cursor-pointer"
                  >
                    Open Locations
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab('users')}
                    className="px-3.5 py-2 rounded-xl border border-amber-300 bg-white text-amber-900 text-xs font-semibold cursor-pointer"
                  >
                    Open Users
                  </button>
                </div>
              </div>
            )}
            {/* Summary Metrics */}
            {stats && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">Total Donors in Scope</p>
                  <p className="text-2xl font-bold text-slate-900 mt-1">{stats.total_donors}</p>
                  <p className="text-[11px] text-slate-400 mt-1 truncate">{scopeBreadcrumb}</p>
                </div>

                <div className="bg-white rounded-2xl border border-amber-200 p-4 shadow-xs">
                  <p className="text-xs font-medium text-amber-800">Low Stock Blood Groups</p>
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {lowBloodGroups.map((item) => (
                      <button
                        key={item.bg}
                        type="button"
                        onClick={() => {
                          setSelectedBg(selectedBg === item.bg ? '' : item.bg);
                          setPage(1);
                        }}
                        className={`px-2 py-1 rounded-lg text-xs font-bold border transition cursor-pointer ${
                          item.total === 0
                            ? 'bg-red-50 text-red-700 border-red-200 hover:bg-red-100'
                            : 'bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100'
                        }`}
                      >
                        {item.bg}: {item.total}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="bg-white rounded-2xl border border-rose-200 p-4 shadow-xs">
                  <p className="text-xs font-medium text-red-700">Rare Negative Groups</p>
                  <p className="text-2xl font-bold text-red-700 mt-1">{negativeStats.total}</p>
                  <p className="text-[11px] text-slate-500 mt-1 truncate">
                    {negativeStats.breakdown.map((b) => `${b.bg} (${b.total})`).join(' · ')}
                  </p>
                </div>

                <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">Areas Covered</p>
                  <p className="text-2xl font-bold text-slate-900 mt-1">
                    {areaCoverage.coveredAreas}{' '}
                    <span className="text-sm font-semibold text-slate-400">
                      / {areaCoverage.totalAreas}
                    </span>
                  </p>
                  <p className="text-[11px] text-slate-500 mt-1 truncate">
                    {areaCoverage.topArea && areaCoverage.topArea.donor_count > 0
                      ? `Top: ${areaCoverage.topArea.name} (${areaCoverage.topArea.donor_count})`
                      : 'No donors registered yet'}
                  </p>
                </div>
              </div>
            )}

            {/* Blood Group Quick Filter Strip */}
            {stats && (
              <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Blood Groups (Tap to Filter)
                  </h2>
                  {selectedBg && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedBg('');
                        setIncludeCompatible(false);
                        setPage(1);
                      }}
                      className="text-xs font-semibold text-red-600 hover:underline cursor-pointer"
                    >
                      Show All Groups
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-4 sm:grid-cols-8 gap-2">
                  {BLOOD_GROUPS.map((bg) => {
                    const count = stats.by_blood_group[bg];
                    const active = selectedBg === bg;
                    return (
                      <button
                        key={bg}
                        type="button"
                        onClick={() => {
                          setSelectedBg(active ? '' : bg);
                          setPage(1);
                        }}
                        className={`rounded-xl p-2.5 text-center border transition cursor-pointer ${
                          active
                            ? 'bg-red-600 text-white border-red-600 shadow-sm shadow-red-600/20'
                            : 'bg-slate-50/70 hover:bg-rose-50/60 border-slate-200 text-slate-800'
                        }`}
                      >
                        <div className="text-sm font-bold">{bg}</div>
                        <div
                          className={`text-[11px] mt-0.5 ${
                            active ? 'text-rose-100' : 'text-slate-500'
                          }`}
                        >
                          {count.total} {count.total === 1 ? 'donor' : 'donors'}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Search, Scoped Location Filters & Actions */}
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3.5">
              <div className="flex flex-col lg:flex-row gap-3 justify-between">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => {
                      setSearchQuery(e.target.value);
                      setPage(1);
                    }}
                    placeholder="Search donor name, house name, phone, or landmark..."
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-red-500"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handleCopyAvailableList}
                    disabled={
                      user.role !== 'city_coord' &&
                      (filterCityId
                        ? filteredCities.filter((c) => c.id === filterCityId).length === 0
                        : filteredCities.length === 0)
                    }
                    className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-slate-200 hover:bg-slate-50 disabled:opacity-50 text-xs font-semibold text-slate-700 cursor-pointer"
                  >
                    {copiedToast ? (
                      <>
                        <Check className="w-4 h-4 text-emerald-600" />
                        Copied!
                      </>
                    ) : (
                      <>
                        <Copy className="w-4 h-4" />
                        Copy List
                      </>
                    )}
                  </button>

                  {user.role !== 'city_coord' && hierarchy && (
                    <button
                      type="button"
                      onClick={() => setCitySnapshotOpen(true)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-red-200 bg-rose-50 hover:bg-rose-100 text-xs font-semibold text-red-700 cursor-pointer"
                    >
                      <LayoutGrid className="w-4 h-4" />
                      Area Summary Card
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => setImportModalOpen(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
                  >
                    <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
                    Import Excel / CSV
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setEditingDonor(null);
                      setDonorModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold shadow-xs shadow-red-600/20 cursor-pointer"
                  >
                    <Plus className="w-4 h-4" />
                    Add Donor
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                {/* Scoped location dropdowns based on role */}
                {user.role === 'super_admin' && hierarchy && (
                  <select
                    value={filterDistrictId}
                    onChange={(e) => {
                      const val = e.target.value ? Number(e.target.value) : '';
                      setFilterDistrictId(val);
                      setFilterMandalamId('');
                      setFilterPanchayatId('');
                      setFilterCityId('');
                      setPage(1);
                    }}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white"
                  >
                    <option value="">All Districts</option>
                    {hierarchy.districts.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} District
                      </option>
                    ))}
                  </select>
                )}

                {(user.role === 'super_admin' || user.role === 'district_admin') && hierarchy && (
                  <select
                    value={filterMandalamId}
                    onChange={(e) => {
                      const val = e.target.value ? Number(e.target.value) : '';
                      setFilterMandalamId(val);
                      setFilterPanchayatId('');
                      setFilterCityId('');
                      setPage(1);
                    }}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white"
                  >
                    <option value="">All Mandalams</option>
                    {filteredMandalams.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} Mandalam
                      </option>
                    ))}
                  </select>
                )}

                {(user.role === 'super_admin' ||
                  user.role === 'district_admin' ||
                  user.role === 'mandalam_coord') &&
                  hierarchy && (
                  <select
                    value={filterPanchayatId}
                    onChange={(e) => {
                      const val = e.target.value ? Number(e.target.value) : '';
                      setFilterPanchayatId(val);
                      setFilterCityId('');
                      setPage(1);
                    }}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white"
                  >
                    <option value="">All Panchayats</option>
                    {filteredPanchayats.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                )}

                {user.role !== 'city_coord' && hierarchy && (
                  <select
                    value={filterCityId}
                    onChange={(e) => {
                      setFilterCityId(e.target.value ? Number(e.target.value) : '');
                      setPage(1);
                    }}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white"
                  >
                    <option value="">All Areas</option>
                    {filteredCities.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                )}

                {user.role === 'city_coord' && (
                  <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 text-xs font-medium text-slate-600">
                    <MapPin className="w-3.5 h-3.5 text-red-500" />
                    Restricted to {user.scope.city_name}
                  </span>
                )}

                {selectedBg && (
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer ml-auto">
                    <input
                      type="checkbox"
                      checked={includeCompatible}
                      onChange={(e) => {
                        setIncludeCompatible(e.target.checked);
                        setPage(1);
                      }}
                      className="w-4 h-4 accent-red-600 rounded"
                    />
                    Include Compatible Groups
                  </label>
                )}
              </div>
            </div>

            {/* Donor Results Summary & Per-Page Selector */}
            <div
              ref={donorListTopRef}
              className="flex flex-wrap items-center justify-between gap-2 px-1 text-xs text-slate-600"
            >
              <div>
                {totalDonorsCount > 0 ? (
                  <span>
                    Showing{' '}
                    <span className="font-semibold text-slate-900">
                      {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, totalDonorsCount)}
                    </span>{' '}
                    of <span className="font-semibold text-slate-900">{totalDonorsCount}</span> donors
                  </span>
                ) : (
                  <span>0 donors</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <label htmlFor="page-size-select" className="text-slate-500">
                  Per page:
                </label>
                <select
                  id="page-size-select"
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setPage(1);
                  }}
                  className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700"
                >
                  <option value={24}>24</option>
                  <option value={48}>48</option>
                  <option value={96}>96</option>
                </select>
              </div>
            </div>

            {/* Donor Cards Grid */}
            {loadingData ? (
              <div className="text-center py-12 text-sm text-slate-400">Loading donors...</div>
            ) : donors.length === 0 ? (
              <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center space-y-2">
                <Droplets className="w-8 h-8 text-slate-300 mx-auto" />
                <p className="text-sm font-semibold text-slate-700">No matching donors found</p>
                <p className="text-xs text-slate-400">
                  Try clearing filters or register a new donor in your area.
                </p>
              </div>
            ) : (
              <>
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {donors.map((donor) => (
                    <DonorCard
                      key={donor.id}
                      donor={donor}
                      onEdit={(d) => {
                        setEditingDonor(d);
                        setDonorModalOpen(true);
                      }}
                      onDelete={handleDeleteDonor}
                    />
                  ))}
                </div>

                {totalPages > 1 && (
                  <div className="bg-white rounded-2xl border border-slate-200 px-4 py-3 shadow-xs flex flex-wrap items-center justify-between gap-3">
                    <div className="text-xs text-slate-500">
                      Page <span className="font-semibold text-slate-900">{page}</span> of{' '}
                      <span className="font-semibold text-slate-900">{totalPages}</span>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        disabled={page <= 1}
                        onClick={() => {
                          setPage((p) => Math.max(1, p - 1));
                          donorListTopRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" />
                        Prev
                      </button>

                      {Array.from({ length: totalPages }, (_, idx) => idx + 1)
                        .filter(
                          (pNum) =>
                            pNum === 1 ||
                            pNum === totalPages ||
                            Math.abs(pNum - page) <= 1,
                        )
                        .reduce<Array<number | 'ellipsis'>>((acc, pNum, idx, arr) => {
                          if (idx > 0 && pNum - arr[idx - 1] > 1) {
                            acc.push('ellipsis');
                          }
                          acc.push(pNum);
                          return acc;
                        }, [])
                        .map((item, idx) =>
                          item === 'ellipsis' ? (
                            <span key={`el-${idx}`} className="px-1.5 text-xs text-slate-400">
                              ...
                            </span>
                          ) : (
                            <button
                              key={item}
                              type="button"
                              onClick={() => {
                                setPage(item);
                                donorListTopRef.current?.scrollIntoView({
                                  behavior: 'smooth',
                                  block: 'start',
                                });
                              }}
                              className={`min-w-[32px] h-8 px-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                                item === page
                                  ? 'bg-red-600 text-white shadow-xs shadow-red-600/20'
                                  : 'border border-slate-200 text-slate-700 hover:bg-slate-50'
                              }`}
                            >
                              {item}
                            </button>
                          ),
                        )}

                      <button
                        type="button"
                        disabled={page >= totalPages}
                        onClick={() => {
                          setPage((p) => Math.min(totalPages, p + 1));
                          donorListTopRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                      >
                        Next
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </main>

      {hierarchy && (
        <>
          <DonorModal
            open={donorModalOpen}
            user={user}
            hierarchy={hierarchy}
            editingDonor={editingDonor}
            onClose={() => setDonorModalOpen(false)}
            onSaved={async () => {
              await loadDonorsAndStats();
              await loadHierarchy();
            }}
          />
          <ImportDonorsModal
            open={importModalOpen}
            user={user}
            hierarchy={hierarchy}
            onClose={() => setImportModalOpen(false)}
            onImported={async () => {
              await loadDonorsAndStats();
              await loadHierarchy();
            }}
          />
          {user.role !== 'city_coord' && (
            <CitySnapshotModal
              open={citySnapshotOpen}
              hierarchy={hierarchy}
              onClose={() => setCitySnapshotOpen(false)}
            />
          )}
        </>
      )}

      <ChangePasswordModal
        open={passwordModalOpen}
        onClose={() => setPasswordModalOpen(false)}
      />
    </div>
  );
}

export default App;
