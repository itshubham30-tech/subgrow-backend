-- Run once: adds priority_score for smart task rotation (higher = shown first).
-- Skip if column already exists.
ALTER TABLE tasks ADD COLUMN priority_score INT DEFAULT 1;
