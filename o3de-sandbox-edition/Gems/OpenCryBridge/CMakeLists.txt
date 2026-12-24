# SPDX-License-Identifier: Apache-2.0 OR MIT

if(COMMAND o3de_gem_setup)
    o3de_gem_setup("OpenCryBridge")
    add_subdirectory(Code)
else()
    # Outside O3DE this builds only the engine-free parts and their tests.
    cmake_minimum_required(VERSION 3.22)
    project(OpenCryBridgeStandalone C CXX)
    enable_testing()
    add_subdirectory(Tests)
endif()
