"""
Run database migrations. Execute from backend_flask_api folder:
  python run_migration.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.mysql_connection import get_connection


def run(conn, sql, description):
    cur = conn.cursor()
    try:
        cur.execute(sql)
        conn.commit()
        print(f"  OK: {description}")
    except Exception as e:
        msg = str(e).lower()
        if (
            "duplicate column" in msg
            or "already exists" in msg
            or "duplicate key" in msg
            or "doesn't exist" in msg
            or "does not exist" in msg
            or "unknown column" in msg
        ):
            print(f"  SKIP (already applied): {description}")
        else:
            raise
    finally:
        cur.close()


def main():
    print("Running migrations...")
    conn = get_connection()
    try:
        run(
            conn,
            "ALTER TABLE users ADD COLUMN google_id VARCHAR(255) NULL UNIQUE",
            "add google_id to users",
        )
        run(
            conn,
            "ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'",
            "add role to users",
        )
        run(
            conn,
            "ALTER TABLE users ADD COLUMN deleted_at DATETIME NULL",
            "add deleted_at to users",
        )
        run(
            conn,
            "ALTER TABLE users ADD COLUMN device_id VARCHAR(255) NULL UNIQUE",
            "add device_id to users",
        )
        run(
            conn,
            "ALTER TABLE users ADD COLUMN profile_image VARCHAR(500) NULL",
            "add profile_image to users",
        )
        run(
            conn,
            "ALTER TABLE users ADD COLUMN profile_picture MEDIUMTEXT NULL",
            "add profile_picture to users",
        )
        run(
            conn,
            """CREATE TABLE IF NOT EXISTS password_reset_tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL,
  token VARCHAR(255) NOT NULL,
  expires_at DATETIME NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_token (token),
  INDEX idx_email (email)
)""",
            "create password_reset_tokens table",
        )
        run(
            conn,
            """CREATE TABLE IF NOT EXISTS suspicious_activity (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  event_type VARCHAR(100) NOT NULL,
  details JSON NULL,
  ip_address VARCHAR(45) NULL,
  device_id VARCHAR(255) NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_suspicious_user (user_id),
  INDEX idx_suspicious_type (event_type)
)""",
            "create suspicious_activity table",
        )
        run(
            conn,
            """CREATE TABLE IF NOT EXISTS user_reports (
  id INT AUTO_INCREMENT PRIMARY KEY,
  reporter_id INT NOT NULL,
  reported_user_id INT NOT NULL,
  reason VARCHAR(500) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'open',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_reports_reporter (reporter_id),
  INDEX idx_reports_reported (reported_user_id)
)""",
            "create user_reports table",
        )
        run(
            conn,
            """CREATE TABLE IF NOT EXISTS admin_flags (
  id INT AUTO_INCREMENT PRIMARY KEY,
  admin_id INT NOT NULL,
  user_id INT NULL,
  task_id INT NULL,
  flag_type VARCHAR(20) NOT NULL,
  reason VARCHAR(500) NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_flags_user (user_id),
  INDEX idx_flags_task (task_id)
)""",
            "create admin_flags table",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'started'",
            "add status to task_history",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN started_at DATETIME NULL",
            "add started_at to task_history",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN completed_at DATETIME NULL",
            "add completed_at to task_history",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN watch_time_seconds INT NULL",
            "add watch_time_seconds to task_history",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN device_id VARCHAR(255) NULL",
            "add device_id to task_history",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD COLUMN ip_address VARCHAR(45) NULL",
            "add ip_address to task_history",
        )
        run(
            conn,
            "CREATE INDEX idx_task_history_user ON task_history(user_id)",
            "add index task_history.user_id",
        )
        run(
            conn,
            "CREATE INDEX idx_task_history_task ON task_history(task_id)",
            "add index task_history.task_id",
        )
        run(
            conn,
            "CREATE INDEX idx_task_history_created ON task_history(created_at)",
            "add index task_history.created_at",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD CONSTRAINT uniq_task_user_task UNIQUE (user_id, task_id)",
            "add unique constraint task_history(user_id, task_id)",
        )
        run(
            conn,
            "CREATE INDEX idx_tasks_creator ON tasks(creator_id)",
            "add index tasks.creator_id",
        )
        run(
            conn,
            "CREATE INDEX idx_tasks_created ON tasks(created_at)",
            "add index tasks.created_at",
        )
        run(
            conn,
            "CREATE INDEX idx_wallet_logs_user ON wallet_logs(user_id)",
            "add index wallet_logs.user_id",
        )
        run(
            conn,
            "CREATE INDEX idx_wallet_logs_created ON wallet_logs(created_at)",
            "add index wallet_logs.created_at",
        )
        run(
            conn,
            "CREATE INDEX idx_daily_stats_user ON daily_stats(user_id)",
            "add index daily_stats.user_id",
        )
        run(
            conn,
            "CREATE INDEX idx_daily_stats_date ON daily_stats(date)",
            "add index daily_stats.date",
        )
        run(
            conn,
            "ALTER TABLE users ADD CONSTRAINT chk_users_coins_nonneg CHECK (coins >= 0)",
            "add non-negative coins check",
        )
        run(
            conn,
            "ALTER TABLE tasks ADD CONSTRAINT fk_tasks_creator FOREIGN KEY (creator_id) REFERENCES users(id) ON DELETE CASCADE",
            "add foreign key tasks.creator_id -> users.id",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD CONSTRAINT fk_task_history_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE",
            "add foreign key task_history.user_id -> users.id",
        )
        run(
            conn,
            "ALTER TABLE task_history ADD CONSTRAINT fk_task_history_task FOREIGN KEY (task_id) REFERENCES tasks(task_id) ON DELETE CASCADE",
            "add foreign key task_history.task_id -> tasks.task_id",
        )
        run(
            conn,
            "ALTER TABLE wallet_logs ADD CONSTRAINT fk_wallet_logs_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE",
            "add foreign key wallet_logs.user_id -> users.id",
        )
        run(
            conn,
            "ALTER TABLE daily_stats ADD CONSTRAINT fk_daily_stats_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE",
            "add foreign key daily_stats.user_id -> users.id",
        )
    finally:
        conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
