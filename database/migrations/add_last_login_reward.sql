-- Daily login reward: when user last claimed (server date).
-- Run once. Uses existing users.coins for balance.
ALTER TABLE users ADD COLUMN last_login_reward DATE NULL;
