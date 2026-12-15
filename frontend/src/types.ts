export type BloodGroup = 'A+' | 'A-' | 'B+' | 'B-' | 'AB+' | 'AB-' | 'O+' | 'O-';
export type RoleType =
  | 'super_admin'
  | 'district_admin'
  | 'mandalam_coord'
  | 'panchayat_coord'
  | 'city_coord';
export type ManageableRoleType = Exclude<RoleType, 'super_admin'>;
export type GenderType = 'Male' | 'Female' | 'Other';
export type UnitType = 'Panchayat' | 'Municipality' | 'Corporation';

export const BLOOD_GROUPS: BloodGroup[] = ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'];

export function formatFullName(name: string): string {
  return (name || '')
    .trim()
    .replace(/\s+/g, ' ')
    .replace(/[A-Za-zÀ-ÖØ-öø-ÿ]+/g, (word) =>
      word ? word.charAt(0).toUpperCase() + word.slice(1).toLowerCase() : word,
    );
}

export const ROLE_LABELS: Record<RoleType, string> = {
  super_admin: 'Super Admin',
  district_admin: 'District Admin',
  mandalam_coord: 'Mandalam Coordinator',
  panchayat_coord: 'Panchayat Coordinator',
  city_coord: 'Area Coordinator',
};

export interface UserScopeInfo {
  district_id: number | null;
  district_name: string | null;
  mandalam_id: number | null;
  mandalam_name: string | null;
  panchayat_id: number | null;
  panchayat_name: string | null;
  city_id: number | null;
  city_name: string | null;
}

export interface User {
  id: number;
  username: string;
  full_name: string;
  phone: string;
  role: RoleType;
  is_active: boolean;
  scope: UserScopeInfo;
  created_at: string;
}

export interface Donor {
  id: number;
  full_name: string;
  blood_group: BloodGroup;
  phone: string;
  whatsapp: string | null;
  date_of_birth: string;
  age: number;
  gender: GenderType;
  house_name: string;
  city_id: number;
  city_name: string;
  panchayat_id: number;
  panchayat_name: string;
  mandalam_id: number;
  mandalam_name: string;
  district_id: number;
  district_name: string;
  address_note: string;
  last_donated_date: string | null;
  is_available: boolean;
  is_eligible: boolean;
  can_donate_now: boolean;
  days_since_donation: number | null;
  days_until_eligible: number;
  next_eligible_date: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface DonorStats {
  total_donors: number;
  available_now: number;
  cooldown_count: number;
  unavailable_count: number;
  by_blood_group: Record<BloodGroup, { total: number; available_now: number }>;
  unit_breakdown: Array<{ name: string; total: number; available_now: number }>;
}

export interface DonorPage {
  items: Donor[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface OrgHierarchy {
  district: { id: number; name: string } | null;
  districts: Array<{ id: number; name: string }>;
  mandalams: Array<{ id: number; name: string; district_id: number }>;
  panchayats: Array<{ id: number; name: string; unit_type: UnitType; mandalam_id: number }>;
  cities: Array<{ id: number; name: string; panchayat_id: number; donor_count: number }>;
}

export interface ImportErrorItem {
  row: number;
  reason: string;
}

export interface ImportResult {
  total_rows: number;
  created_count: number;
  updated_count: number;
  skipped_count: number;
  created_areas_count?: number;
  created_areas?: string[];
  errors: ImportErrorItem[];
}
