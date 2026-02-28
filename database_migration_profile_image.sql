-- Migration: Add profile_image column to users table
-- This column stores URLs to uploaded profile images or Google photo URLs
-- Priority: manual_upload_image > google_photo_url > default avatar

-- Add profile_image column (VARCHAR for URL storage)
ALTER TABLE users ADD COLUMN profile_image VARCHAR(500) NULL;

-- Optional: Add index for faster lookups (if needed)
-- CREATE INDEX idx_users_profile_image ON users(profile_image);

-- Note: The backend code automatically adds this column if missing,
-- but you can run this migration manually for production deployments.
