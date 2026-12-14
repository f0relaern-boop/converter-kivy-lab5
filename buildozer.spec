[app]
title = Converter
package.name = converter
package.domain = org.student
source.dir = .
source.include_exts = py
version = 1.0

requirements = python3==3.11.6,kivy==2.3.2
p4a.branch = v2024.01.21

orientation = portrait
fullscreen = 0

android.api = 34
android.build_tools_version = 34.0.0
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
