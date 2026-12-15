import React, { useState } from 'react';
import { Droplets, Eye, EyeOff, Lock, Server, ShieldCheck, User as UserIcon } from 'lucide-react';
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

const BLOOD_TYPES = ['A+', 'A−', 'B+', 'B−', 'AB+', 'AB−', 'O+', 'O−'];

// Serif for headings. Falls back to Georgia if the Fraunces font isn't loaded.
const displayFont: React.CSSProperties = {
  fontFamily: '"Fraunces", Georgia, "Times New Roman", serif',
};

const fieldClass =
  'w-full h-12 pl-11 pr-4 rounded-xl border border-stone-300 bg-white text-sm text-stone-900 placeholder:text-stone-400 transition focus:outline-none focus:ring-4 focus:ring-red-600/15 focus:border-red-600';
const labelClass =
  'block mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-stone-500';

export const LoginView: React.FC<LoginViewProps> = ({ onSuccess }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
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
    <div className="min-h-screen grid lg:grid-cols-2 bg-[#fdfaf7]">
      {/* Poster */}
      <section className="relative overflow-hidden flex flex-col justify-between min-h-[16rem] lg:min-h-screen p-6 sm:p-8 lg:p-12 bg-[#2a070d] text-[#fbf3ea]">
        <img
          src={POSTER_IMAGE}
          alt=""
          className="absolute inset-0 w-full h-full object-cover"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-[#2a070d]/70 via-transparent to-[#2a070d]/90" />

        <div className="relative flex items-center gap-3">
          <span className="inline-flex items-center justify-center w-10 h-10 shrink-0 rounded-xl bg-red-600 text-white shadow-lg shadow-red-900/40">
            <Droplets className="w-5 h-5" />
          </span>
          <span className="text-xl font-medium tracking-tight" style={displayFont}>
            BloodLink
          </span>
        </div>

        <div className="relative max-w-md mt-10 lg:mt-0">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e0c2b4]">
            Blood Donors Registry
          </p>
          <h2
            className="mt-3 text-3xl sm:text-4xl lg:text-5xl leading-[1.08] tracking-tight"
            style={displayFont}
          >
            The right donor, found in time.
          </h2>
          <p className="hidden sm:block mt-4 max-w-sm text-sm leading-relaxed text-[#e0c2b4]">
            One registry for every area — keep donor records current and reach the right blood
            group when it matters.
          </p>
          <ul className="hidden lg:flex flex-wrap gap-2 mt-8" aria-label="Blood groups">
            {BLOOD_TYPES.map((type) => (
              <li
                key={type}
                className="px-3 py-1 rounded-full border border-white/20 bg-white/5 text-xs font-semibold tracking-wide backdrop-blur-sm"
              >
                {type}
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Sign in */}
      <main className="flex items-center justify-center px-5 sm:px-8 py-10 lg:py-12">
        <div className="w-full max-w-sm">
          <h1
            className="text-3xl sm:text-4xl font-medium tracking-tight text-stone-900"
            style={displayFont}
          >
            Welcome back
          </h1>
          <p className="mt-2 text-sm text-stone-500">Authorized Admin &amp; Coordinator Portal</p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            <div>
              <label htmlFor="login-username" className={labelClass}>
                Username
              </label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-stone-400 absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="login-username"
                  type="text"
                  required
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter your username"
                  className={fieldClass}
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className={labelClass}>
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-stone-400 absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className={`${fieldClass} pr-12`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-1/2 -translate-y-1/2 inline-flex items-center justify-center w-8 h-8 rounded-lg text-stone-400 hover:text-stone-700 hover:bg-stone-100 transition cursor-pointer"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full h-12 px-4 rounded-xl bg-red-600 hover:bg-red-700 disabled:opacity-60 text-white font-semibold text-sm shadow-lg shadow-red-600/25 transition cursor-pointer"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-8 pt-5 border-t border-stone-200">
            <div className="flex items-start justify-between gap-4">
              <span className="inline-flex items-start gap-2 text-xs leading-relaxed text-stone-500">
                <ShieldCheck className="w-3.5 h-3.5 mt-0.5 shrink-0 text-red-600" />
                Role-scoped access · Super Admin to Area Level
              </span>
              <button
                type="button"
                onClick={() => setShowServerConfig((v) => !v)}
                className="inline-flex items-center gap-1.5 shrink-0 text-xs text-stone-400 hover:text-stone-700 transition cursor-pointer"
              >
                <Server className="w-3 h-3" />
                API URL
              </button>
            </div>

            {showServerConfig && (
              <div className="mt-4 p-3 rounded-xl bg-stone-50 border border-stone-200 space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <label
                    htmlFor="login-server-url"
                    className="block text-[11px] leading-relaxed font-medium text-stone-500"
                  >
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
                  id="login-server-url"
                  type="text"
                  value={serverUrl}
                  onChange={(e) => setServerUrl(e.target.value)}
                  placeholder={defaultServerUrl || 'https://your-app.onrender.com'}
                  className="w-full h-9 px-3 rounded-lg border border-stone-300 text-xs bg-white focus:outline-none focus:ring-4 focus:ring-red-600/15 focus:border-red-600"
                />
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
};

// Poster artwork, embedded so this file needs no separate image.
const POSTER_IMAGE =
  'data:image/webp;base64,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';