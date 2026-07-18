@echo off
REM Builds the stt-bridge Rust CLI with the MSVC toolchain environment sourced,
REM since link.exe from VS BuildTools 18 is not on the ambient PATH.
call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
cd /d "C:\Users\Suhail\Documents\GitHub\vox-ai\stt-bridge"
"C:\Users\Suhail\.cargo\bin\cargo.exe" build --release
