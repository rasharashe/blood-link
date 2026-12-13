# BloodLink — Free Production Deployment Guide (Persistent Database + HTTPS)

BloodLink runs as a **single Docker container** (FastAPI API + built React frontend) and keeps all data permanently when paired with a **free managed PostgreSQL database** (or a persistent Docker volume on a VPS).

---

## Architecture for $0/month Permanent Production

1. **Database (Free Forever, Persistent):** [Neon](https://neon.tech) or [Supabase](https://supabase.com) Free PostgreSQL (no credit card required; data survives every container restart and redeploy).
2. **App Hosting (Free Forever, HTTPS + Custom Domain):** [Koyeb](https://www.koyeb.com) Free Web Service or [Render](https://render.com) Free Web Service (builds straight from your GitHub `Dockerfile` or Docker Hub image).

---

## Step 1 — Create Your Permanent Free PostgreSQL Database (2 minutes)

1. Sign up at **[neon.tech](https://neon.tech)** (free tier, no card required).
2. Create a project named `bloodlink`.
3. Copy the **Connection String** (`postgresql://user:password@ep-....aws.neon.tech/neondb?sslmode=require`).

> BloodLink automatically creates all tables, indexes, and your initial `super_admin` user in PostgreSQL on first boot.

---

## Step 2 — Deploy the App Live for Free (Choose Either Option)

### Option A: Koyeb Free (Recommended — Docker + Custom Domain + No Monthly Postgres Expiry)

1. Sign in at **[app.koyeb.com](https://app.koyeb.com)** with GitHub.
2. Click **Create Web Service** → **GitHub** → select **`rasharashe/blood-link`** (`main` branch).
3. Under **Builder**, select **Dockerfile** (uses root `Dockerfile`).
4. Under **Instance**, select **Free** (`Eco` / `Free`).
5. Under **Ports**, make sure port **`8000`** (`HTTP`, `/`) is exposed, and set health check path to **`/api/health`**.
6. Add **Environment Variables**:
   - `DATABASE_URL` = *(paste your Neon `postgresql://...` connection string)*
   - `BLOODLINK_SECRET_KEY` = *(any long random 32+ character string)*
   - `SUPER_ADMIN_USERNAME` = `superadmin`
   - `SUPER_ADMIN_PASSWORD` = *(your strong Super Admin password)*
   - `SUPER_ADMIN_FULL_NAME` = `Super Admin`
   - `SUPER_ADMIN_PHONE` = *(your phone number)*
7. Click **Deploy**. Your live HTTPS URL (`https://...koyeb.app`) goes live in ~2 minutes!

### Option B: Render Free Blueprint (`render.yaml`)

1. Sign in at **[dashboard.render.com](https://dashboard.render.com)** with GitHub.
2. Click **New** → **Blueprint** → select **`rasharashe/blood-link`** (auto-reads `render.yaml`).
3. Paste `DATABASE_URL` (from Neon) and `SUPER_ADMIN_PASSWORD`, then click **Apply**.
4. Your live HTTPS URL (`https://bloodlink-xxxx.onrender.com`) goes live in ~3 minutes.

### Option C: Build & Push with Docker (Docker Hub / VPS / Cloud Run / Koyeb)

```bash
# Build production image (React UI + FastAPI backend)
docker build -t YOUR_DOCKERHUB_USER/bloodlink:latest .

# Push to Docker Hub
docker login
docker push YOUR_DOCKERHUB_USER/bloodlink:latest
```

Or run on any server/VPS with persistent local SQLite storage using `docker-compose.yml`:

```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your secrets
docker compose up -d --build
```

---

## Step 3 — Custom Domain (Optional, Free SSL)

- **Koyeb:** Service → **Settings** → **Domains** → **Add Domain** → add your domain's `CNAME` record pointing to Koyeb (`cname.koyeb.app`). Free HTTPS certificate is issued automatically.
- **Render:** Service → **Settings** → **Custom Domains** → **Add Custom Domain** → add the `CNAME`/`A` record at your domain DNS (e.g., Cloudflare DNS). Free Let's Encrypt SSL is issued automatically.
