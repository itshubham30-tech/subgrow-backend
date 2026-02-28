-- Migration: Task Flow Tables for Xenovo App
-- Adds columns to task_history and creates daily_stats table

-- Ensure task_history has required columns
ALTER TABLE task_history 
ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'pending',
ADD COLUMN IF NOT EXISTS started_at DATETIME NULL,
ADD COLUMN IF NOT EXISTS completed_at DATETIME NULL,
ADD COLUMN IF NOT EXISTS watch_time_seconds INT NULL;

-- Create daily_stats table if not exists
CREATE TABLE IF NOT EXISTS daily_stats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    date DATE NOT NULL,
    tasks_completed_today INT DEFAULT 0,
    coins_earned_today INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY unique_user_date (user_id, date),
    INDEX idx_user_id (user_id),
    INDEX idx_date (date),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Ensure wallet_logs has coins_added column (or use amount if exists)
-- wallet_logs should already exist, but ensure it has proper structure
-- If wallet_logs uses 'amount' instead of 'coins_added', that's fine
