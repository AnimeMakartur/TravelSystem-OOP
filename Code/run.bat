@echo off
chcp 65001 >nul
REM ================================================================
REM  TravelSystem — єдиний скрипт запуску: САМ збирає C++ ядро
REM  (Controllers\travelcore.dll) і запускає програму (Main.py).
REM
REM Використання:
REM   run.bat                        — GUI, база DataBase\travel_db.json
REM   run.bat <файл_бд.json>         — GUI з вказаною базою
REM   run.bat --console [бд.json]    — консольний режим (без вікна, PyQt6 не потрібен)
REM   run.bat --build [args...]      — примусово перезібрати DLL, потім запуск
REM   run.bat --build-only           — лише зібрати travelcore.dll і вийти
REM
REM Збірка ядра: порядок пошуку компілятора g++ -> clang++ -> MSVC cl.
REM ================================================================
cd /d "%~dp0"

set "NEED_BUILD=0"
set "BUILD_ONLY=0"
set "ARGS="

:parse_args
if /i "%~1"=="" goto :args_done
if /i "%~1"=="--build" (
    set "NEED_BUILD=1"
) else if /i "%~1"=="--build-only" (
    set "NEED_BUILD=1"
    set "BUILD_ONLY=1"
) else (
    set "ARGS=%ARGS% "%~1""
)
shift
goto :parse_args

:args_done

if %NEED_BUILD%==1 goto :do_build
if exist Controllers\travelcore.dll goto :build_ok
echo Не знайдено Controllers\travelcore.dll — збираю автоматично...

:do_build
call :build_core
if %errorlevel% neq 0 (
    echo Помилка збірки ядра.
    exit /b 1
)

:build_ok
if %BUILD_ONLY%==1 exit /b 0

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Помилка: не знайдено python у PATH.
    exit /b 1
)

REM PyQt6 потрібен лише для GUI; у --console режимі перевірку пропускаємо
echo %ARGS% | findstr /i /c:"--console" >nul
if %errorlevel% neq 0 (
    python -c "import PyQt6" >nul 2>nul
    if %errorlevel% neq 0 (
        echo Помилка: не встановлено PyQt6. Встановіть: pip install PyQt6
        exit /b 1
    )
)

echo === Запуск TravelSystem ===
python Main.py %ARGS%
exit /b %errorlevel%

REM ================================================================
REM  Збірка C++ ядра у shared-бібліотеку Controllers\travelcore.dll
REM ================================================================
:build_core
set "SOURCES=Models\Src\City.cpp Models\Src\Lane.cpp Models\Src\PathStep.cpp Models\Src\Tourist.cpp Models\Src\TouristDestination.cpp Models\Src\Attraction.cpp Models\Src\Museum.cpp Models\Src\Route.cpp Models\Src\TravelPlan.cpp Controllers\Src\Algorithms.cpp Controllers\Src\TravelSystem.cpp Controllers\Src\c_api.cpp"

REM -static (g++/clang++) та /MT (cl): лінкуємо libgcc/libstdc++/winpthread ВСЕРЕДИНУ dll,
REM щоб на цільовій машині не бракувало libstdc++-6.dll, libgcc_s_seh-1.dll, libwinpthread-1.dll.
where g++ >nul 2>nul
if %errorlevel%==0 (
    g++ -std=c++17 -O2 -Wall -Wextra -shared -static -D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH -I Models\Include -I Controllers\Include %SOURCES% -o Controllers\travelcore.dll
    goto :build_core_done
)

where clang++ >nul 2>nul
if %errorlevel%==0 (
    clang++ -std=c++17 -O2 -Wall -Wextra -shared -static -D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH -I Models\Include -I Controllers\Include %SOURCES% -o Controllers\travelcore.dll
    goto :build_core_done
)

REM Fallback: MSVC (Visual Studio Build Tools) через vcvarsall + cl /LD
for %%V in ("C:\Program Files\Microsoft Visual Studio\2022\BuildTools" "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools" "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools") do (
    if exist "%%~V\vc\Auxiliary\Build\vcvarsall.bat" (
        call "%%~V\vc\Auxiliary\Build\vcvarsall.bat" x64 >nul
        cl /nologo /std:c++17 /O2 /W4 /EHsc /LD /MT /D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH /I Models /I Controllers %SOURCES% /Fe:Controllers\travelcore.dll
        goto :build_core_done
    )
)

echo Помилка: не знайдено компілятор (g++, clang++ або MSVC Build Tools).
exit /b 1

:build_core_done
if %errorlevel% neq 0 (
    echo Помилка збірки бібліотеки.
    exit /b 1
)
echo Готово: Controllers\travelcore.dll
exit /b 0
