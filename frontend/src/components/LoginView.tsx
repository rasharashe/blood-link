import React, { useState } from 'react';
import { Droplets, Lock, Server, ShieldCheck, User as UserIcon } from 'lucide-react';
import {
  api,
  getApiBaseUrl,
  getDefaultApiBaseUrl,
  setApiBaseUrl,
  setStoredToken,
} from '../api';
import type { User } from '../types';

interface LoginViewProps {
  onSuccess: (user: User) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onSuccess }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [showServerConfig, setShowServerConfig] = useState(false);
  const [serverUrl, setServerUrl] = useState(getApiBaseUrl());

  const defaultServerUrl = getDefaultApiBaseUrl();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      setApiBaseUrl(serverUrl);
      const res = await api.login(username.trim(), password);
      setStoredToken(res.access_token);
      onSuccess(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-rose-50 via-white to-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-5">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-red-600 text-white shadow-lg shadow-red-600/25">
            <Droplets className="w-8 h-8" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">BloodLink</h1>
          <p className="text-sm text-slate-500">
            Authorized Admin &amp; Coordinator Portal
          </p>
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-200/80 p-6 space-y-5">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Username
              </label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  required
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter your username"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-red-500/20 focus:border-red-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-red-500/20 focus:border-red-500"
                />
              </div>
            </div>

            {error && (
              <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3.5 py-2.5">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white font-semibold text-sm shadow-sm shadow-red-600/20 transition cursor-pointer"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="pt-3 border-t border-slate-100">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <ShieldCheck className="w-3.5 h-3.5 text-red-600" />
                Role-scoped access · Super Admin to Area Level
              </span>
              <button
                type="button"
                onClick={() => setShowServerConfig((v) => !v)}
                className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <Server className="w-3 h-3" />
                API URL
              </button>
            </div>

            {showServerConfig && (
              <div className="mt-3 p-2.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <label className="block text-[11px] font-medium text-slate-500">
                    Backend Server URL (blank = same domain on web; Android uses your Render URL)
                  </label>
                  {serverUrl.trim().replace(/\/+$/, '') !== defaultServerUrl && (
                    <button
                      type="button"
                      onClick={() => {
                        setServerUrl(defaultServerUrl);
                        setApiBaseUrl('');
                      }}
                      className="text-[11px] font-semibold text-red-600 hover:underline shrink-0 cursor-pointer"
                    >
                      Reset
                    </button>
                  )}
                </div>
                <input
                  type="text"
                  value={serverUrl}
                  onChange={(e) => setServerUrl(e.target.value)}
                  placeholder={defaultServerUrl || 'https://your-app.onrender.com'}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white"
                />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
