# BloodLink — Hierarchical Blood Donor Registry

A clean, role-scoped Blood Bank & Donor Registry built with **FastAPI + SQLite** (backend), **React + TypeScript + Tailwind CSS** (web frontend + PWA), and **Capacitor** (Android wrapper).

The application starts as a **pure, unseeded instance** containing only a **Super Admin** bootstrapped from secret credentials in `backend/.env`. All Districts, Mandalams, Panchayats, Areas, users, and donors are created from the UI after login.

## Hierarchy & Access Control
1. **Super Admin** (`super_admin`): Global access across all Districts. Creates Districts, lower location units, and all lower admin/coordinator accounts via the **Users** and **Locations** pages.
2. **District Admin** (`district_admin`): Full view/search & management across all Mandalams, Panchayats, and Areas in their assigned District. Can create/edit Mandalam, Panchayat, and Area coordinators below them.
3. **Mandalam Coordinator** (`mandalam_coord`): View/search & manage donors and units inside their Mandalam. Can create/edit Panchayat and Area coordinators inside their Mandalam.
4. **Panchayat Coordinator** (`panchayat_coord`): View/search & manage donors across Areas in their Panchayat. Can create/edit Area coordinators inside their Panchayat.
5. **Area Coordinator** (`city_coord`): Restricted strictly to their assigned Area — can register, search, update, and mark donors only within their own Area.

## Initial Super Admin Secret Setup (`backend/.env`)
Edit `/backend/.env` (kept out of git via `.gitignore`; see `/backend/.env.example` for template):
```env
BLOODLINK_SECRET_KEY=replace-with-strong-random-jwt-secret
SUPER_ADMIN_USERNAME=superadmin
SUPER_ADMIN_PASSWORD=ChangeMe@2026
SUPER_ADMIN_FULL_NAME=Super Admin
SUPER_ADMIN_PHONE=9847000000
```

On first backend startup, if no `super_admin` exists in SQLite, `app.bootstrap` creates it automatically from these environment values. You can also create or reset the Super Admin password from CLI:
```bash
cd backend
.venv/bin/python -m app.bootstrap --reset
```

## Running Locally (Web App)

### 1. Build the Frontend (optional if serving via FastAPI)
```bash
cd frontend
npm run build
```

### 2. Start the FastAPI Backend
```bash
cd backend
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```
- App URL (when `frontend/dist` is built): `http://127.0.0.1:8000/`
- API docs: `http://127.0.0.1:8000/docs`

### Development Mode (Vite HMR + API)
```bash
cd frontend
npm run dev
```

## Building the Android App (Capacitor)
1. Build the web bundle and copy assets to Android:
   ```bash
   cd frontend
   npm run build
   npx cap copy android
   ```
2. Open `frontend/android/` in **Android Studio** to run on an emulator/device or generate a signed APK.
3. On the Android login screen, tap **API URL** and enter your FastAPI server address (for Android Emulator use `http://10.0.2.2:8000`; for a physical phone on Wi-Fi use `http://<YOUR_PC_LAN_IP>:8000`).
