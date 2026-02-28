-- Run once: adds created_at for cooldown check in complete_task.
-- Skip if column already exists.
ALTER TABLE task_history ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
