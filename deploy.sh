#!/bin/bash
set -e

echo "=== Breathe ESG Deploy Script ==="

# Backend
echo "→ Installing Python deps..."
cd backend
pip install -r requirements.txt

echo "→ Running migrations..."
python manage.py migrate

echo "→ Seeding data..."
python seed.py 2>/dev/null || echo "(seed already run)"

echo "→ Collecting static..."
python manage.py collectstatic --noinput

# Frontend
echo "→ Building React..."
cd ../frontend
npm install
npm run build

echo ""
echo "=== Deploy complete ==="
echo "Start backend: cd backend && gunicorn core.wsgi:application"
echo "Serve frontend: cd frontend/build && python -m http.server 3000"
