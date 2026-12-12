-- Execute as the private app role in a dedicated database before migrate
CREATE SCHEMA IF NOT EXISTS coffee;
REVOKE ALL ON SCHEMA coffee FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA coffee REVOKE ALL ON TABLES FROM PUBLIC;
