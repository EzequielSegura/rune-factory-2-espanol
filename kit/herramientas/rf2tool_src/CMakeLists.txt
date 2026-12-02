# Compila rf2tool fuera de Windows (en Windows ya viene herramientas/rf2tool.exe):
#   cmake -S herramientas/rf2tool_src -B build_rf2tool && cmake --build build_rf2tool
#   cp build_rf2tool/rf2tool herramientas/
cmake_minimum_required(VERSION 3.20)
project(rf2tool CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_executable(rf2tool main.cpp util.cpp nds_rom.cpp blz.cpp arm9_image.cpp elf32.cpp patcher.cpp names.cpp)
