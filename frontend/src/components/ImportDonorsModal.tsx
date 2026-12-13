import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { ImportResult, OrgHierarchy, User } from '../types';

interface ImportDonorsModalProps {
  open: boolean;
  user: User;
  hierarchy: OrgHierarchy;
  onClose: () => void;
  onImported: () => void;
}

export const ImportDonorsModal: React.FC<ImportDonorsModalProps> = ({
  open,
  user,
  hierarchy,
  onClose,
  onImported,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [defaultCityId, setDefaultCityId] = useState<number | ''>('');
  const [createMissingAreas, setCreateMissingAreas] = useState(false);
  const [defaultPanchayatId, setDefaultPanchayatId] = useState<number | ''>('');
  const [uploading, setUploading] = useState(false);
  const [downloading, setDownloading] = useState<'xlsx' | 'csv' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);

  const canCreateAreas = user.role !== 'city_coord';

  useEffect(() => {
    if (!open) return;
    setSelectedFile(null);
    setError(null);
    setResult(null);
    setDefaultCityId(user.scope.city_id ?? '');
    setCreateMissingAreas(false);
    setDefaultPanchayatId(
      user.scope.panchayat_id ??
        (hierarchy.panchayats.length === 1 ? hierarchy.panchayats[0].id : ''),
    );
  }, [open, user.scope.city_id, user.scope.panchayat_id, hierarchy.panchayats]);

  if (!open) return null;

  const handleDownloadSample = async (format: 'xlsx' | 'csv') => {
    setError(null);
    setDownloading(format);
    try {
      await api.downloadImportTemplate(format);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to download template');
    } finally {
      setDownloading(null);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please select an Excel (.xlsx) or CSV (.csv) file first.');
      return;
    }
    setError(null);
    setResult(null);
    setUploading(true);
    try {
      const res = await api.importDonors(selectedFile, defaultCityId, {
        createMissingAreas: canCreateAreas && createMissingAreas,
        defaultPanchayatId,
      });
      setResult(res);
      if (
        res.created_count > 0 ||
        res.updated_count > 0 ||
        (res.created_areas_count ?? 0) > 0
      ) {
        onImported();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-xl border border-slate-200">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 sticky top-0 bg-white z-10">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-red-600" />
            <h2 className="text-lg font-bold text-slate-900">
              Bulk Import Donors (Excel / CSV)
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleUpload} className="p-5 space-y-5">
          {/* Step 1: Sample File & Column Guide */}
          <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-slate-800">
                  1. Download Sample File & Format Guide
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Includes sample rows and valid Areas inside your scope (up to 5,000 donors per upload). Existing mobile numbers are automatically updated with new fields like House Name or DOB.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={downloading !== null}
                  onClick={() => handleDownloadSample('xlsx')}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs font-semibold cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  {downloading === 'xlsx' ? 'Downloading...' : 'Sample Excel (.xlsx)'}
                </button>
                <button
                  type="button"
                  disabled={downloading !== null}
                  onClick={() => handleDownloadSample('csv')}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 disabled:opacity-60 text-slate-700 text-xs font-semibold cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  {downloading === 'csv' ? 'Downloading...' : 'Sample CSV (.csv)'}
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-slate-200/70 text-xs">
              <div className="bg-white rounded-lg p-2.5 border border-slate-200/70 space-y-1">
                <div className="font-semibold text-red-700">Required Columns</div>
                <ul className="text-slate-600 space-y-0.5">
                  <li>
                    <code className="font-semibold text-slate-800">full_name</code> — Donor full name
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">blood_group</code> — A+, A-, B+, B-, AB+, AB-, O+, O-
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">phone</code> — Mobile number (7–20 digits)
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">date_of_birth</code> — YYYY-MM-DD (or fallback <code className="font-semibold text-slate-800">age</code>)
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">area</code> — Area name (or pick Default Area below)
                  </li>
                </ul>
              </div>

              <div className="bg-white rounded-lg p-2.5 border border-slate-200/70 space-y-1">
                <div className="font-semibold text-slate-700">Optional Columns</div>
                <ul className="text-slate-600 space-y-0.5">
                  <li>
                    <code className="font-semibold text-slate-800">house_name</code> — Donor&apos;s house name
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">gender</code> — Male / Female / Other
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">panchayat</code> — Needed only if area name repeats
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">whatsapp</code> — Defaults to phone if blank
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">address_note</code>,{' '}
                    <code className="font-semibold text-slate-800">notes</code> — Ward / remarks
                  </li>
                  <li>
                    <code className="font-semibold text-slate-800">last_donated_date</code> (YYYY-MM-DD),{' '}
                    <code className="font-semibold text-slate-800">is_available</code> (Yes/No)
                  </li>
                </ul>
              </div>
            </div>
          </div>

          {/* Step 2: Area Options & Default Fallback */}
          <div className="space-y-3">
            <label className="block text-xs font-bold text-slate-700">
              2. Area Options &amp; Auto-Create Settings
            </label>

            {canCreateAreas && (
              <div className="rounded-xl border border-red-200/80 bg-rose-50/40 p-3.5 space-y-2.5">
                <label className="flex items-start gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={createMissingAreas}
                    onChange={(e) => setCreateMissingAreas(e.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-red-600 focus:ring-red-500 cursor-pointer"
                  />
                  <div className="text-xs">
                    <div className="font-bold text-slate-800">
                      Auto-create missing Areas if not already created
                    </div>
                    <div className="text-slate-600 mt-0.5">
                      When an <code className="font-semibold">area</code> in the file does not exist yet, create it automatically under the selected Panchayat and add the donor.
                    </div>
                  </div>
                </label>

                {createMissingAreas && (
                  <div className="pt-1 pl-6 space-y-1">
                    <label className="block text-[11px] font-semibold text-slate-700">
                      Parent Panchayat for new Areas (used when &apos;panchayat&apos; column is blank)
                    </label>
                    <select
                      value={defaultPanchayatId}
                      onChange={(e) =>
                        setDefaultPanchayatId(e.target.value ? Number(e.target.value) : '')
                      }
                      disabled={user.role === 'panchayat_coord'}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white disabled:bg-slate-100"
                    >
                      <option value="">
                        {hierarchy.panchayats.length === 0
                          ? 'No Panchayats found — create a Panchayat under Locations first'
                          : 'Select Parent Panchayat (required unless spreadsheet includes panchayat column)'}
                      </option>
                      {hierarchy.panchayats.map((p) => {
                        const m = hierarchy.mandalams.find((x) => x.id === p.mandalam_id);
                        return (
                          <option key={p.id} value={p.id}>
                            {p.name} ({p.unit_type}{m ? ` · ${m.name}` : ''})
                          </option>
                        );
                      })}
                    </select>
                  </div>
                )}
              </div>
            )}

            <div className="space-y-1">
              <label className="block text-[11px] font-semibold text-slate-600">
                Target / Default Area (used when a row leaves &apos;area&apos; blank)
              </label>
              {user.role === 'city_coord' ? (
                <div className="px-3 py-2 rounded-xl bg-slate-100 text-xs font-medium text-slate-700 border border-slate-200">
                  Locked to your assigned Area: <span className="font-bold text-red-700">{user.scope.city_name}</span>
                </div>
              ) : (
                <select
                  value={defaultCityId}
                  onChange={(e) => setDefaultCityId(e.target.value ? Number(e.target.value) : '')}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
                >
                  <option value="">Use &apos;area&apos; column from spreadsheet</option>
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
          </div>

          {/* Step 3: File Picker */}
          <div className="space-y-1.5">
            <label className="block text-xs font-bold text-slate-700">
              3. Upload Excel (.xlsx) or CSV (.csv) File
            </label>
            <label className="flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 hover:border-red-400 bg-slate-50/70 hover:bg-rose-50/30 p-6 cursor-pointer transition text-center">
              <Upload className="w-7 h-7 text-red-600" />
              {selectedFile ? (
                <div>
                  <p className="text-sm font-semibold text-slate-900">{selectedFile.name}</p>
                  <p className="text-xs text-slate-500">
                    {(selectedFile.size / 1024).toFixed(1)} KB · Click to choose another file
                  </p>
                </div>
              ) : (
                <div>
                  <p className="text-sm font-semibold text-slate-700">
                    Click to select `.xlsx` or `.csv` file
                  </p>
                  <p className="text-xs text-slate-400">
                    Supports 1,000+ donor records in a single upload
                  </p>
                </div>
              )}
              <input
                type="file"
                accept=".xlsx,.xlsm,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
                onChange={(e) => {
                  setSelectedFile(e.target.files?.[0] || null);
                  setError(null);
                  setResult(null);
                }}
                className="hidden"
              />
            </label>
          </div>

          {error && (
            <div className="flex items-start gap-2 text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3.5 py-2.5">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2.5">
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="inline-flex items-center gap-1.5 font-bold text-emerald-700">
                  <CheckCircle2 className="w-4 h-4" />
                  {result.created_count} created
                </span>
                {result.updated_count > 0 && (
                  <>
                    <span className="text-slate-400">·</span>
                    <span className="font-bold text-blue-700">
                      {result.updated_count} updated
                    </span>
                  </>
                )}
                {(result.created_areas_count ?? 0) > 0 && (
                  <>
                    <span className="text-slate-400">·</span>
                    <span className="font-bold text-purple-700">
                      {result.created_areas_count} new area(s) created
                    </span>
                  </>
                )}
                <span className="text-slate-400">·</span>
                <span className="text-slate-600">Total rows: {result.total_rows}</span>
                {result.skipped_count > 0 && (
                  <>
                    <span className="text-slate-400">·</span>
                    <span className="font-semibold text-amber-700">
                      {result.skipped_count} skipped
                    </span>
                  </>
                )}
              </div>

              {result.created_areas && result.created_areas.length > 0 && (
                <div className="rounded-lg bg-purple-50 border border-purple-200 px-3 py-2 text-xs text-purple-900">
                  <span className="font-semibold">Created Areas:</span>{' '}
                  {result.created_areas.join(', ')}
                </div>
              )}

              {result.errors.length > 0 && (
                <div className="max-h-36 overflow-y-auto rounded-lg bg-white border border-amber-200 p-2.5 space-y-1 text-xs">
                  {result.errors.map((errItem, idx) => (
                    <div key={idx} className="text-amber-800">
                      <span className="font-semibold">Row {errItem.row}:</span> {errItem.reason}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-medium text-slate-600 hover:bg-slate-50 cursor-pointer"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={uploading || !selectedFile}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white text-sm font-semibold cursor-pointer"
            >
              <Upload className="w-4 h-4" />
              {uploading ? 'Importing...' : 'Import Donors'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
