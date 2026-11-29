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
REM УВАГА: скрипт НЕ змінює поточну папку викликника (pushd/popd), тому
REM його безпечно викликати через call з будь-якого каталогу.
REM ================================================================
pushd "%~dp0" || exit /b 1
call :main %*
set "RC=%errorlevel%"
popd
exit /b %RC%

:main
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

REM У PATH може бути кілька python (зокрема заглушка Microsoft Store у WindowsApps),
REM і не факт, що той python, що перший у PATH, бачить пакети з pip.
REM Тому вибираємо інтерпретатор за ФАКТИЧНИМ import і запускаємо програму ним же.
set "PYTHON="
echo %ARGS% | findstr /i /c:"--console" >nul
if %errorlevel% neq 0 (
    REM GUI: потрібен інтерпретатор зі встановленим PyQt6
    if not defined PYTHON python -c "import PyQt6" >nul 2>nul && set "PYTHON=python"
    if not defined PYTHON py -3 -c "import PyQt6" >nul 2>nul && set "PYTHON=py -3"
    if not defined PYTHON python3 -c "import PyQt6" >nul 2>nul && set "PYTHON=python3"
) else (
    REM --console: PyQt6 не потрібен, достатньо будь-якого робочого python
    if not defined PYTHON python -c "import sys" >nul 2>nul && set "PYTHON=python"
    if not defined PYTHON py -3 -c "import sys" >nul 2>nul && set "PYTHON=py -3"
    if not defined PYTHON python3 -c "import sys" >nul 2>nul && set "PYTHON=python3"
)
if not defined PYTHON (
    echo Помилка: не знайдено робочий python у PATH; для GUI потрібен ще й PyQt6.
    echo Встановіть PyQt6 у той самий інтерпретатор, який стартує першим:
    echo     python -m pip install PyQt6
    echo або через py-лаунчер:  py -3 -m pip install PyQt6
    exit /b 1
)

echo === Запуск TravelSystem (%PYTHON%) ===
%PYTHON% Main.py %ARGS%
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
