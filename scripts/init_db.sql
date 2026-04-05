-- Create the nsw_permit_ai database if it doesn't exist
SELECT 'CREATE DATABASE nsw_permit_ai'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'nsw_permit_ai')\gexec
