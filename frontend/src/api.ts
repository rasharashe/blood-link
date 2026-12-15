import { Capacitor } from '@capacitor/core';
import type {
  BloodGroup,
  Donor,
  DonorPage,
  DonorStats,
  GenderType,
  ImportResult,
  ManageableRoleType,
  OrgHierarchy,
  UnitType,
  User,
} from './types';

const TOKEN_KEY = 'bloodlink_token';
const DEFAULT_NATIVE_API_URL = 'https://bloodonors.onrender.com';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function getApiBaseUrl(): string {
  const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
  if (envUrl && envUrl.trim()) return envUrl.trim().replace(/\/+$/, '');
  if (Capacitor.isNativePlatform()) return DEFAULT_NATIVE_API_URL;
  return '';
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const base = getApiBaseUrl();
  const res = await fetch(`${base}${path}`, { ...options, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        const loc = Array.isArray(data.detail[0].loc)
          ? data.detail[0].loc.filter((x: unknown) => x !== 'body').join('.')
          : '';
        message = loc ? `${loc}: ${data.detail[0].msg}` : data.detail[0].msg;
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),

  me: () => request<User>('/api/auth/me'),

  changePassword: (current_password: string, new_password: string) =>
    request<{ message: string }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),

  listDonors: (params: {
    blood_group?: BloodGroup | '';
    include_compatible?: boolean;
    q?: string;
    district_id?: number | '';
    mandalam_id?: number | '';
    panchayat_id?: number | '';
    city_id?: number | '';
    only_available?: boolean;
  }) => {
    const sp = new URLSearchParams();
    if (params.blood_group) sp.set('blood_group', params.blood_group);
    if (params.include_compatible) sp.set('include_compatible', 'true');
    if (params.q?.trim()) sp.set('q', params.q.trim());
    if (params.district_id) sp.set('district_id', String(params.district_id));
    if (params.mandalam_id) sp.set('mandalam_id', String(params.mandalam_id));
    if (params.panchayat_id) sp.set('panchayat_id', String(params.panchayat_id));
    if (params.city_id) sp.set('city_id', String(params.city_id));
    if (params.only_available) sp.set('only_available', 'true');
    const qs = sp.toString();
    return request<Donor[]>(`/api/donors${qs ? `?${qs}` : ''}`);
  },

  listDonorsPage: (params: {
    blood_group?: BloodGroup | '';
    include_compatible?: boolean;
    q?: string;
    district_id?: number | '';
    mandalam_id?: number | '';
    panchayat_id?: number | '';
    city_id?: number | '';
    only_available?: boolean;
    page?: number;
    page_size?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params.blood_group) sp.set('blood_group', params.blood_group);
    if (params.include_compatible) sp.set('include_compatible', 'true');
    if (params.q?.trim()) sp.set('q', params.q.trim());
    if (params.district_id) sp.set('district_id', String(params.district_id));
    if (params.mandalam_id) sp.set('mandalam_id', String(params.mandalam_id));
    if (params.panchayat_id) sp.set('panchayat_id', String(params.panchayat_id));
    if (params.city_id) sp.set('city_id', String(params.city_id));
    if (params.only_available) sp.set('only_available', 'true');
    if (params.page) sp.set('page', String(params.page));
    if (params.page_size) sp.set('page_size', String(params.page_size));
    const qs = sp.toString();
    return request<DonorPage>(`/api/donors/paginated${qs ? `?${qs}` : ''}`);
  },

  donorStats: (params: {
    district_id?: number | '';
    mandalam_id?: number | '';
    panchayat_id?: number | '';
    city_id?: number | '';
  }) => {
    const sp = new URLSearchParams();
    if (params.district_id) sp.set('district_id', String(params.district_id));
    if (params.mandalam_id) sp.set('mandalam_id', String(params.mandalam_id));
    if (params.panchayat_id) sp.set('panchayat_id', String(params.panchayat_id));
    if (params.city_id) sp.set('city_id', String(params.city_id));
    const qs = sp.toString();
    return request<DonorStats>(`/api/donors/stats${qs ? `?${qs}` : ''}`);
  },

  createDonor: (payload: {
    full_name: string;
    blood_group: BloodGroup;
    phone: string;
    whatsapp?: string;
    date_of_birth: string;
    gender: GenderType;
    house_name?: string;
    city_id: number;
    address_note: string;
    last_donated_date: string | null;
    is_available: boolean;
    notes: string;
  }) =>
    request<Donor>('/api/donors', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateDonor: (
    id: number,
    payload: Partial<{
      full_name: string;
      blood_group: BloodGroup;
      phone: string;
      whatsapp: string;
      date_of_birth: string;
      gender: GenderType;
      house_name: string;
      city_id: number;
      address_note: string;
      last_donated_date: string | null;
      is_available: boolean;
      notes: string;
    }>,
  ) =>
    request<Donor>(`/api/donors/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  toggleAvailability: (id: number, is_available: boolean) =>
    request<Donor>(`/api/donors/${id}/availability`, {
      method: 'PATCH',
      body: JSON.stringify({ is_available }),
    }),

  markDonated: (id: number, donated_date?: string) =>
    request<Donor>(`/api/donors/${id}/mark-donated`, {
      method: 'POST',
      body: JSON.stringify({ donated_date: donated_date || null }),
    }),

  deleteDonor: (id: number) =>
    request<{ message: string }>(`/api/donors/${id}`, {
      method: 'DELETE',
    }),

  getHierarchy: () => request<OrgHierarchy>('/api/org/hierarchy'),

  createDistrict: (name: string) =>
    request<{ id: number; name: string }>('/api/org/districts', {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),

  createMandalam: (name: string, district_id?: number) =>
    request<{ id: number; name: string; district_id: number }>('/api/org/mandalams', {
      method: 'POST',
      body: JSON.stringify({ name, district_id }),
    }),

  createPanchayat: (name: string, unit_type: UnitType, mandalam_id: number) =>
    request<{ id: number; name: string; unit_type: UnitType; mandalam_id: number }>(
      '/api/org/panchayats',
      {
        method: 'POST',
        body: JSON.stringify({ name, unit_type, mandalam_id }),
      },
    ),

  createCity: (name: string, panchayat_id: number) =>
    request<{ id: number; name: string; panchayat_id: number; donor_count: number }>(
      '/api/org/cities',
      {
        method: 'POST',
        body: JSON.stringify({ name, panchayat_id }),
      },
    ),

  deleteDistrict: (id: number) =>
    request<{ message: string }>(`/api/org/districts/${id}`, {
      method: 'DELETE',
    }),

  deleteMandalam: (id: number) =>
    request<{ message: string }>(`/api/org/mandalams/${id}`, {
      method: 'DELETE',
    }),

  deletePanchayat: (id: number) =>
    request<{ message: string }>(`/api/org/panchayats/${id}`, {
      method: 'DELETE',
    }),

  deleteCity: (id: number) =>
    request<{ message: string }>(`/api/org/cities/${id}`, {
      method: 'DELETE',
    }),

  listUsers: (params?: {
    q?: string;
    role?: string;
    district_id?: number | '';
    is_active?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.q?.trim()) sp.set('q', params.q.trim());
    if (params?.role) sp.set('role', params.role);
    if (params?.district_id) sp.set('district_id', String(params.district_id));
    if (params?.is_active === 'true' || params?.is_active === 'false') {
      sp.set('is_active', params.is_active);
    }
    const qs = sp.toString();
    return request<User[]>(`/api/users${qs ? `?${qs}` : ''}`);
  },

  createUser: (payload: {
    full_name: string;
    username: string;
    phone: string;
    password: string;
    role: ManageableRoleType;
    district_id?: number;
    mandalam_id?: number;
    panchayat_id?: number;
    city_id?: number;
  }) =>
    request<User>('/api/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateUser: (
    id: number,
    payload: Partial<{
      full_name: string;
      username: string;
      phone: string;
      password: string;
      role: ManageableRoleType;
      district_id: number;
      mandalam_id: number;
      panchayat_id: number;
      city_id: number;
      is_active: boolean;
    }>,
  ) =>
    request<User>(`/api/users/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  updateUserStatus: (id: number, is_active: boolean) =>
    request<User>(`/api/users/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active }),
    }),

  downloadImportTemplate: async (format: 'xlsx' | 'csv') => {
    const token = getStoredToken();
    const base = getApiBaseUrl();
    const res = await fetch(`${base}/api/donors/import-template?format=${format}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error(`Failed to download sample file (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `bloodlink_donors_sample.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  importDonors: async (
    file: File,
    defaultCityId?: number | '',
    options?: {
      createMissingAreas?: boolean;
      defaultPanchayatId?: number | '';
    },
  ) => {
    const token = getStoredToken();
    const base = getApiBaseUrl();
    const formData = new FormData();
    formData.append('file', file);
    if (defaultCityId) {
      formData.append('default_city_id', String(defaultCityId));
    }
    if (options?.createMissingAreas) {
      formData.append('create_missing_areas', 'true');
      if (options.defaultPanchayatId) {
        formData.append('default_panchayat_id', String(options.defaultPanchayatId));
      }
    }
    const res = await fetch(`${base}/api/donors/import`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!res.ok) {
      let message = `Import failed (${res.status})`;
      try {
        const rawText = await res.text();
        if (rawText) {
          try {
            const data = JSON.parse(rawText);
            if (typeof data.detail === 'string') {
              message = data.detail;
            } else if (Array.isArray(data.detail)) {
              message = data.detail
                .map((item: { loc?: unknown[]; msg?: string }) => item?.msg || JSON.stringify(item))
                .join('; ');
            }
          } catch {
            message = `Import failed (${res.status}): ${rawText.slice(0, 180)}`;
          }
        }
      } catch {
        // ignore
      }
      throw new Error(message);
    }
    return res.json() as Promise<ImportResult>;
  },
};
