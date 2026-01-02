# Database Migrations with Flyway

This directory contains SQL migration files managed by Flyway.

## Migration File Naming

Flyway uses a specific naming convention:
- **Format**: `V{version}__{description}.sql`
- **Version**: Sequential number (V1, V2, V3, ...)
- **Description**: Underscore-separated description
- **Example**: `V1__create_jobs_table.sql`

## Creating a New Migration

1. Create a new SQL file in this directory:
   ```bash
   touch migrations/V2__add_user_table.sql
   ```

2. Write your SQL:
   ```sql
   CREATE TABLE users (
       id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
       name VARCHAR(255) NOT NULL,
       created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
   );
   ```

3. Run migration:
   ```bash
   make migrate
   # Or
   ./scripts/migrate.sh migrate
   ```

## Running Migrations

### Using Makefile (Recommended)
```bash
make migrate          # Run all pending migrations
make migrate-info     # Show migration status
make migrate-validate # Validate migrations
```

### Using Script
```bash
./scripts/migrate.sh migrate    # Run migrations
./scripts/migrate.sh info       # Show status
./scripts/migrate.sh validate   # Validate
./scripts/migrate.sh baseline   # Baseline existing database
```

### Using Docker Compose
```bash
docker-compose up flyway        # Run migrations
docker-compose run flyway info  # Show status
```

## Migration Rules

1. **Version numbers must be sequential**: V1, V2, V3...
2. **Files are immutable**: Once applied, don't modify them
3. **Use transactions**: Each migration runs in a transaction
4. **Idempotent**: Use `IF NOT EXISTS` where possible
5. **Descriptive names**: Use clear descriptions in filename

## Example Migration

```sql
-- V1__create_jobs_table.sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    status VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
```

## Troubleshooting

### Check Migration Status
```bash
make migrate-info
```

### Validate Migrations
```bash
make migrate-validate
```

### Baseline Existing Database
If you have an existing database without Flyway tracking:
```bash
make migrate-baseline
```

