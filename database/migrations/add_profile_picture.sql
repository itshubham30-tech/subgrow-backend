-- Run once: adds profile_picture column for user avatar (base64 or URL).
ALTER TABLE users ADD COLUMN profile_picture MEDIUMTEXT NULL;
