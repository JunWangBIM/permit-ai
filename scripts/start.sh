#!/usr/bin/env bash
set -euo pipefail

echo "========================================="
echo " NSW Permit AI — Starting Services"
echo "========================================="

# Check .env exists
if [ ! -f .env ]; then
    echo "⚠️  No .env file found. Copying from .env.example..."
    cp .env.example .env
    echo "   Please edit .env and add your API keys before continuing."
    exit 1
fi

# Start Docker services
echo "🚀 Starting Docker services..."
docker-compose up -d

# Wait for PostgreSQL
echo "⏳ Waiting for PostgreSQL..."
until docker-compose exec -T postgres pg_isready -U onyx > /dev/null 2>&1; do
    sleep 2
done
echo "✅ PostgreSQL is ready"

# Wait for Redis
echo "⏳ Waiting for Redis..."
until docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; do
    sleep 2
done
echo "✅ Redis is ready"

# Run database migrations
echo "🔄 Running database migrations..."
docker-compose exec -T backend alembic upgrade head
echo "✅ Migrations complete"

# Wait for Onyx
echo "⏳ Waiting for Onyx (this may take a minute)..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:3000/health > /dev/null 2>&1; then
        echo "✅ Onyx is ready"
        break
    fi
    if [ "$i" -eq 30 ]; then
        echo "⚠️  Onyx not responding after 60s — it may still be starting up"
    fi
    sleep 2
done

echo ""
echo "========================================="
echo " NSW Permit AI — All Services Running"
echo "========================================="
echo ""
echo " 🌐 Backend API:   http://localhost:8000"
echo " 📚 API Docs:      http://localhost:8000/docs"
echo " 🔍 Onyx:          http://localhost:3000"
echo " 🐘 PostgreSQL:    localhost:5432"
echo " 📮 Redis:         localhost:6379"
echo ""
echo " Next steps:"
echo "   1. Edit .env with your API keys"
echo "   2. Run: python scripts/setup_knowledge_base.py"
echo "   3. Test: curl http://localhost:8000/health"
echo ""
