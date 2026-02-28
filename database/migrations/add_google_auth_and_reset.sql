-- Google Sign-In: link account by google_id
ALTER TABLE users ADD COLUMN google_id VARCHAR(255) NULL UNIQUE;

-- Allow NULL password for Google-only users (run only if your DB allows; otherwise skip)
-- ALTER TABLE users MODIFY COLUMN password_hash VARCHAR(255) NULL;

-- Forgot password: store reset tokens (expire in 1 hour)
CREATE TABLE IF NOT EXISTS password_reset_tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL,
  token VARCHAR(255) NOT NULL,
  expires_at DATETIME NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_token (token),
  INDEX idx_email (email)
);
