# Android app wrapper (Gradle project)
This Android Studio project packages the responsive WaterCare web app in a native Android WebView shell. It is a real Android project source, but no APK is prebuilt because it needs your deployed HTTPS backend URL and Android SDK/build environment.

1. Deploy the Flask backend to a persistent HTTPS host first (Vercel's filesystem is not persistent for SQLite; configure a persistent database).
2. Open this `android` folder in Android Studio.
3. Edit `app/src/main/java/com/califnco/watercare/MainActivity.kt` and replace `https://YOUR-DEPLOYED-APP-URL/` with your HTTPS URL.
4. Let Gradle sync; install Android SDK 35 if prompted.
5. Test on an Android device/emulator.
6. Build > Generate Signed Bundle / APK. Create and securely retain your own signing key.

The WebView requires the backend to be online. It is not an offline native implementation of the business logic; all app data and role workflows are served by the Python backend. Keep HTTPS enabled and do not put API secrets in this Android source.
