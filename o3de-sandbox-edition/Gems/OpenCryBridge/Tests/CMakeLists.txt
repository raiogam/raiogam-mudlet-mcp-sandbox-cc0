# SPDX-License-Identifier: Apache-2.0 OR MIT
# Everything here builds without O3DE. Run Scripts/setup.py first, then:
#   cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure

find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(GEM ${CMAKE_CURRENT_SOURCE_DIR}/..)

add_executable(HeadersTests HeadersTests.c ${GEM}/Code/Source/OpenHeaders/OpenHeaders.c PosixCpp.cpp)
target_include_directories(HeadersTests PRIVATE ${GEM}/Code/Include)
add_test(NAME Headers COMMAND HeadersTests)

add_executable(BridgeTests BridgeTests.cpp ${GEM}/Code/Source/Host/DotNetHost.cpp)
target_include_directories(BridgeTests PRIVATE ${GEM}/Code/Include)
target_compile_features(BridgeTests PRIVATE cxx_std_17)
target_link_libraries(BridgeTests PRIVATE ${CMAKE_DL_LIBS})
add_test(NAME Bridge COMMAND BridgeTests ${GEM}/Managed/bin/runtime ${GEM}/Samples/Scripts)

add_test(NAME ConvertScene COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test_convert_scene.py)
