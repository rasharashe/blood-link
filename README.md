# BloodLink — Hierarchical Blood Donor Registry

A simple, clean, role-scoped Blood Bank & Donor Registry built with **FastAPI + SQLite** (backend), **React + TypeScript + Tailwind CSS** (web frontend + PWA), and **Capacitor** (Android wrapper).

## Hierarchy & Access Control
1. **District Admin** (`district_admin`): Full view/search & management across all Mandalams, Panchayats, and Cities in their District. Can create Mandalams, Panchayats, Cities, and coordinators below them.
2. **Mandalam Coordinator** (`mandalam_coord`): View/search & manage donors and units inside their Mandalam. Can create Panchayats, Cities, Panchayat Coordinators, and City Coordinators inside their Mandalam.
3. **Panchayat Coordinator** (`panchayat_coord`): View/search & manage donors across Cities in their Panchayat. Can create Cities and City Coordinators inside their Panchayat.
4. **City / Area Coordinator** (`city_coord`): Restricted strictly to their assigned City/Area — can register, search, update, and mark donors only within their own City/Area.

## Running Locally (Web App)

### 1. Start the FastAPI Backend
```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Start the React Web Frontend
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

## Demo Coordinator Accounts (Password: `password123`)
- **District Admin (Malappuram):** `district_malappuram`
- **Mandalam Coordinator (Tirur):** `mandalam_tirur`
- **Panchayat Coordinator (Tirur Municipality):** `panchayat_tirur`
- **City Coordinator (Tirur Town):** `city_tirurtown`
- **City Coordinator (Payyanangadi):** `city_payyanangadi`

## Building the Android App (Capacitor)
1. Build the web bundle and sync Android:
   ```bash
   cd frontend
   npm run build
   npx cap sync android
   ```
2. Open `frontend/android/` in **Android Studio** to run on an emulator/device or generate a signed APK.
3. On the Android login screen, tap **API URL** and enter your FastAPI server address (for Android Emulator use `http://10.0.2.2:8000`; for a physical phone on Wi-Fi use `http://<YOUR_PC_LAN_IP>:8000`).
