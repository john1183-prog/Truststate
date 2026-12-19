# Trust Estate

Trust Estate is a mobile-first Nigerian property discovery and professional enquiry platform. The application is a React/Vite frontend backed by FastAPI, PostgreSQL and Cloudinary.

## Product workflows

- Public visitors browse approved property listings, filter/search, request inspections and save properties locally on their device.
- Agents register, create pending listings, manage property photos, respond to viewing requests and receive database-backed notifications.
- Lawyers register with a Nigerian Bar enrollment number. Administrators manually verify professional credentials before a lawyer can appear in the public directory or receive legal enquiries.
- Visitors submit legal-service enquiries. Administrators assign them to verified lawyers; assigned lawyers can update the lead through pending, contacted, completed or cancelled states.
- Administrators review property submissions, manage agent/lawyer accounts, and manage inspection and legal enquiries.

Legal services are lead capture, not appointment bookings or payments. Trust Estate does not perform automated title verification or provide legal advice. Property reviews and in-app buyer-agent chat are not enabled. Notifications currently use database-backed polling.

## Local development

### Backend

1. Create a PostgreSQL database and copy `backend/.env.example` to `backend/.env`.
2. Create a virtual environment and install dependencies:

   ```bash
   cd backend
   python -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   uvicorn main:app --reload --port 8000
   ```

3. Keep the database URL on a non-production database. Startup applies additive compatibility migrations and creates missing tables.
4. Bootstrap the first administrator manually with `ADMIN_EMAIL` and `ADMIN_PASSWORD` set in the environment, then run `python scripts/seed_admin.py`. Do not enable automatic public administrator registration.

### Frontend

1. Copy `frontend/.env.example` to `frontend/.env`.
2. Install and start:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

The frontend uses `VITE_API_URL` to reach the backend. The backend CORS allow-list must include the exact frontend origin.

## Verification

Backend integration tests require a real PostgreSQL database:

```bash
cd backend
pip install -r requirements-test.txt
pytest -q
```

Frontend checks:

```bash
cd frontend
npm audit --audit-level=moderate
npm run lint
npm run build
npm ci --prefix e2e
npm audit --prefix e2e --audit-level=moderate
npm --prefix e2e exec -- playwright install chromium
npm run test:e2e
```

GitHub Actions runs backend PostgreSQL integration tests, the frontend build, and full-stack Chromium onboarding tests on pull requests and pushes.

## Required environment variables

Backend: `DATABASE_URL`, `JWT_SECRET_KEY`, `ALLOWED_ORIGINS`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`.

Frontend: `VITE_API_URL`.

Use a unique high-entropy JWT secret per environment. Preview must use its own PostgreSQL database and Cloudinary credentials; never point Preview at Production. No transactional email provider is currently configured, so email verification and self-service password reset are not available yet.

## Deployment notes

The frontend and backend are separate Vercel projects. Configure Production environment variables only for Production. Configure a separate Neon branch/database and Preview-specific CORS/API variables before enabling Preview API workflows. Do not promote a preview build to Production until database migrations, Cloudinary operations and the full browser journey have been verified.
