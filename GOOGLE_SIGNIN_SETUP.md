# Google Sign-In setup (fix "choose account but doesn't sign in")

When you tap "Sign in with Google" and pick an account but nothing happens, the backend is rejecting the token because **GOOGLE_CLIENT_ID** doesn't match the token.

## Do this

### 1. Google Cloud Console

1. Go to [Google Cloud Console](https://console.cloud.google.com/) → your project.
2. **APIs & Services** → **Credentials**.
3. Create **two** OAuth 2.0 Client IDs (if you don't have them yet):
   - **Android**: Application type = Android, package name = your app (e.g. `com.example.creator_promotion_app`), add your SHA-1.
   - **Web application**: Application type = Web (no redirect URL needed for mobile backend auth).

### 2. Backend (.env or environment)

Set **both** client IDs, comma-separated (so either Android or Web token will work):

```env
GOOGLE_CLIENT_ID=YOUR_WEB_CLIENT_ID.apps.googleusercontent.com,YOUR_ANDROID_CLIENT_ID.apps.googleusercontent.com
```

Example:

```env
GOOGLE_CLIENT_ID=123456789-abc.apps.googleusercontent.com,123456789-xyz.apps.googleusercontent.com
```

Use the **full** Client ID strings from the Credentials page.

### 3. Flutter (optional but recommended)

In `frontend_flutter_app/lib/core/utils/app_constants.dart` set the **Web** client ID (same as the first one in GOOGLE_CLIENT_ID):

```dart
static const String googleWebClientId = 'YOUR_WEB_CLIENT_ID.apps.googleusercontent.com';
```

This makes the app send a token the backend can verify with the Web client ID. If you leave `googleWebClientId` empty, the app uses the Android client ID and the backend **must** have that Android client ID in `GOOGLE_CLIENT_ID`.

### 4. Restart

- Restart the Flask server after changing `.env`.
- Rebuild/restart the app after changing `app_constants.dart`.

After this, choosing a Google account should complete sign-in.
