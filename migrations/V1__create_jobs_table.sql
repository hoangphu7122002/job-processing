-- Migration: create jobs table
-- Version: 1

-- Enable UUID extension (if not already enabled)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create jobs table
CREATE TABLE IF NOT EXISTS jobs (
    id              UUID PRIMARY KEY         NOT NULL DEFAULT uuid_generate_v4(),
    parent_id       UUID                     ,
    status          VARCHAR(255)              NOT NULL,
    type            VARCHAR(255)              NOT NULL,
    sqs_message_id  VARCHAR(255)             ,
    error           TEXT                     ,
    input           TEXT                     ,
    output          TEXT                     ,
    
    created_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP WITH TIME ZONE,
    deleted_at      TIMESTAMP WITH TIME ZONE,
    
    FOREIGN KEY (parent_id) REFERENCES jobs(id) ON DELETE CASCADE
);

-- Create indexes
CREATE INDEX idx_jobs_status ON jobs(status) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_type ON jobs(type) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_parent_id ON jobs(parent_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_created_at ON jobs(created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_status_type ON jobs(status, type) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_parent_status ON jobs(parent_id, status) WHERE deleted_at IS NULL;

