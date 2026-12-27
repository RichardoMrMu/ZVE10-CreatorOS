cmake_minimum_required(VERSION 3.16)
project(zve10_creator_hud C)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)

add_library(creator_hud STATIC
    overlay_prompter.c
    overlay_level_hist.c
    overlay_safezone.c
    overlay_burst_safety.c
    overlay_timelapse_hdr.c
)
target_include_directories(creator_hud PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})

add_executable(test_hud_host test_hud_host.c)
target_link_libraries(test_hud_host PRIVATE creator_hud)

enable_testing()
add_test(NAME hud_host_invariants COMMAND test_hud_host)
