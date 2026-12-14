cmake_minimum_required(VERSION 3.19)
set(ZOS_TOOLCHAIN sdcc)
include($ENV{ZOS_PATH}/cmake/zos_init.cmake)
project(paper_parade C ASM)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/bin")
find_program(PARADE_OBJCOPY NAMES objcopy REQUIRED)
set(CMAKE_OBJCOPY ${PARADE_OBJCOPY})
zos_use(zvb)
find_package(ZVB_SDK REQUIRED)
zos_use(zgdk)
find_package(ZGDK REQUIRED)
zos_use(zar)
find_package(ZAR REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

add_executable(parade src/main.c src/stage.c src/cache.c)
# SDCC writes the map beside the linked IHX. The SDK emits the raw binary in bin/.
set_target_properties(parade PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/debug")
target_include_directories(parade PRIVATE src ${CMAKE_BINARY_DIR} $ENV{ZVB_SDK_PATH}/include)
target_link_libraries(parade PRIVATE zgdk zvb_gfx zvb_sound zar core)
target_compile_options(parade PRIVATE --opt-code-speed)
zos_add_outputs(parade WITH_EXTENSION NONE)

set(scenes title candles winter plaza clock finale)
foreach(scene IN LISTS scenes)
    gif2zeal(parade BIT 8 COLORS 32 UNIQUE TILEMAP FILES assets/${scene}.gif)
endforeach()
gif2zeal(parade BIT 8 COLORS 32 FILES assets/sprites.gif)

# ZAR's inputs are build outputs. Declare those edges explicitly so a clean
# parallel build and an incremental artist edit run the same pipeline.
function(pack name)
    set(folder ${CMAKE_BINARY_DIR}/pack/${name})
    file(MAKE_DIRECTORY ${folder})
    set(inputs)
    foreach(source IN LISTS ARGN)
        get_filename_component(file ${source} NAME)
        add_custom_command(OUTPUT ${folder}/${file}
            COMMAND ${CMAKE_COMMAND} -E copy ${source} ${folder}/${file}
            DEPENDS ${source} VERBATIM)
        list(APPEND inputs ${folder}/${file})
    endforeach()
    zar_create(parade INPUT ${folder} OUTPUT ${name}.zar)
    add_custom_command(OUTPUT ${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/${name}.zar APPEND DEPENDS ${inputs})
endfunction()
set(converted ${CMAKE_BINARY_DIR}/assets)
foreach(scene IN LISTS scenes)
    pack(${scene} ${converted}/${scene}.zts ${converted}/${scene}.ztm)
    add_dependencies(parade_${scene}_zar parade_${scene}_asset)
endforeach()
pack(theater ${converted}/sprites.zts ${converted}/sprites.ztp ${CMAKE_SOURCE_DIR}/assets/parade.zmt)
add_dependencies(parade_theater_zar parade_sprites_asset)

# Bind the show to the verified composition before calling the SDK ROM parser.
add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/score.h
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/score_header.py
            ${CMAKE_SOURCE_DIR}/assets/parade.zmt ${CMAKE_BINARY_DIR}/score.h
    DEPENDS assets/parade.zmt tools/score_header.py tools/score.py VERBATIM)
target_sources(parade PRIVATE ${CMAKE_BINARY_DIR}/score.h)

set(graphics_inputs ${converted}/sprites.ztp ${converted}/sprites.zts)
foreach(scene IN LISTS scenes)
    list(APPEND graphics_inputs ${converted}/${scene}.ztm ${converted}/${scene}.zts)
endforeach()
add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/graphics.h
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/graphics_header.py
            ${CMAKE_BINARY_DIR}/graphics.h ${graphics_inputs}
    DEPENDS tools/graphics_header.py ${graphics_inputs} VERBATIM)
target_sources(parade PRIVATE ${CMAKE_BINARY_DIR}/graphics.h)
