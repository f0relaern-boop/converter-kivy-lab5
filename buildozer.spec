[app]

# (str) Title of your application
title = Конвертер величин и валют

# (str) Package name
package.name = converter

# (str) Package domain (needed for android/ios packaging)
package.domain = org.example

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py

# (list) List of exclusions using pattern matching
source.exclude_patterns = test_app.py,test_regress.py,test_report.md,__pycache__

# (str) Application versioning (method 1)
version = 1.0

# (list) Application requirements
# python3 and kivy are pinned to the versions that build reliably.
requirements = python3,kivy==2.3.2

# (str) Presplash of the application
# presplash.filename = %(source.dir)s/data/presplash.png

# (str) Icon of the application
# icon.filename = %(source.dir)s/data/icon.png

# (str) Supported orientation (one of landscape, sensorLandscape, portrait or all)
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (bool) Allow the application to be backed up
android.allow_backup = True

# (list) Permissions
# android.permissions = INTERNET

# (int) Target Android API, should be as high as possible.
android.api = 34

# (int) Minimum API your APK will support.
android.minapi = 21

# (int) Android NDK version to use
android.ndk = 25b

# (bool) Automatically accept the Android SDK license during build.
android.accept_sdk_license = True

# (list) Android application meta-data to set (key=value format)
# android.meta_data =

# (list) Android library paths the APK will need
# android.library_references =

# (str) Android logcat filters to use
# android.logcat_filters = *:S python:D

# (bool) Copy library instead of making a libpymodules.so
# android.copy_libs = 1

# (str) The Android arch to build for
android.archs = arm64-v8a

# (str) python-for-android branch to use
p4a.branch = v2024.01.21

# (str) The android bootstrap to use
p4a.bootstrap = sdl2

# (int) Number of retries for the download
# p4a.retries = 3

# (str) Custom source folders for requirements
# requirements.source.kivy = ../../kivy

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 1