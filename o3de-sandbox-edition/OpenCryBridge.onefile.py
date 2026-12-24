#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""OpenCryBridge for Open 3D Engine, as one text file.

Save this text as OpenCryBridge.py and run:  python3 OpenCryBridge.py <folder>
It creates <folder>/OpenCryBridge. Then read README.md in there.
"""
import sys
from pathlib import Path

FILES = {}

FILES['.gitignore'] = '''
External/
bin/
obj/
build/
__pycache__/
'''

FILES['CMakeLists.txt'] = '''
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
'''

FILES['Code/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_pal_dir(pal_dir ${CMAKE_CURRENT_LIST_DIR}/Platform/${PAL_PLATFORM_NAME} "${gem_restricted_path}" "${gem_path}" "${gem_parent_relative_path}")
include(${pal_dir}/PAL_${PAL_PLATFORM_NAME_LOWERCASE}.cmake OPTIONAL)
if(NOT PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED)
    return()
endif()

ly_add_target(
    NAME ${gem_name}.API INTERFACE
    NAMESPACE Gem
    FILES_CMAKE
        opencrybridge_api_files.cmake
    INCLUDE_DIRECTORIES
        INTERFACE
            Include
    BUILD_DEPENDENCIES
        INTERFACE
            AZ::AzCore
)

ly_add_target(
    NAME ${gem_name} ${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}
    NAMESPACE Gem
    FILES_CMAKE
        opencrybridge_files.cmake
    INCLUDE_DIRECTORIES
        PUBLIC
            Include
        PRIVATE
            Source
    BUILD_DEPENDENCIES
        PUBLIC
            Gem::${gem_name}.API
        PRIVATE
            AZ::AzFramework
            Legacy::CryCommon
            ${CMAKE_DL_LIBS}
)

ly_add_source_properties(
    SOURCES
        Source/Clients/Module.cpp
    PROPERTY COMPILE_DEFINITIONS
        VALUES
            O3DE_GEM_NAME=${gem_name}
            O3DE_GEM_VERSION=${gem_version}
)

foreach(variant Clients Servers Unified Tools Builders)
    ly_create_alias(NAME ${gem_name}.${variant} NAMESPACE Gem TARGETS Gem::${gem_name})
    ly_create_alias(NAME ${gem_name}.${variant}.API NAMESPACE Gem TARGETS Gem::${gem_name}.API)
endforeach()

o3de_add_variant_dependencies_for_gem_dependencies(GEM_NAME ${gem_name} VARIANTS Clients Servers Unified Tools Builders)
'''

FILES['Code/Include/OpenCryBridge/BridgeAbi.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * The boundary between the engine and C#. Plain C, no C++ types, no exceptions.
 *
 * Units on this boundary are always O3DE units: metres, right-handed, Z up, Y forward.
 * Strings are UTF-8 and only valid for the duration of the call that passes them.
 * Every function must be called on the main thread.
 *
 * Changing a struct means raising OCB_ABI_VERSION and updating Managed/OpenCry.Managed/Abi.cs.
 */
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OCB_ABI_VERSION 1u

typedef uint64_t OcbEntity;   /* AZ::EntityId value; 0 is "none" */
typedef uint64_t OcbInstance; /* managed behaviour handle; 0 is "none" */

typedef struct OcbVec3
{
    float x, y, z;
} OcbVec3;

typedef struct OcbTransform
{
    OcbVec3 position;
    float qx, qy, qz, qw;
    float scale; /* O3DE entities have uniform scale */
} OcbTransform;

typedef struct OcbRayHit
{
    OcbEntity entity;
    OcbVec3 position;
    OcbVec3 normal;
    float distance;
} OcbRayHit;

typedef enum OcbLogLevel
{
    OCB_LOG_INFO = 0,
    OCB_LOG_WARNING = 1,
    OCB_LOG_ERROR = 2
} OcbLogLevel;

/* Implemented by the engine. Functions returning int32_t return 1 on success, 0 on failure. */
typedef struct OcbHostApi
{
    uint32_t version;
    uint32_t size;
    void* context; /* passed back as the first argument of every call */

    void (*log)(void* context, int32_t level, const char* message);
    int32_t (*execute_command)(void* context, const char* command);
    /* Copies up to capacity bytes including the terminator. Returns the full length without it, or -1. */
    int32_t (*get_cvar)(void* context, const char* name, char* buffer, int32_t capacity);

    int32_t (*entity_exists)(void* context, OcbEntity entity);
    int32_t (*entity_name)(void* context, OcbEntity entity, char* buffer, int32_t capacity);
    OcbEntity (*entity_find)(void* context, const char* name);
    OcbEntity (*entity_parent)(void* context, OcbEntity entity);

    /* Batched: one crossing for any number of entities. Return how many succeeded. */
    int32_t (*get_transforms)(void* context, const OcbEntity* entities, OcbTransform* out, int32_t count);
    int32_t (*set_transforms)(void* context, const OcbEntity* entities, const OcbTransform* in, int32_t count);

    int32_t (*raycast)(void* context, OcbVec3 start, OcbVec3 direction, float distance, OcbEntity ignore, OcbRayHit* hit);
    int32_t (*get_velocity)(void* context, OcbEntity entity, OcbVec3* out);
    int32_t (*set_velocity)(void* context, OcbEntity entity, OcbVec3 velocity);
    int32_t (*apply_impulse)(void* context, OcbEntity entity, OcbVec3 impulse);

    /* Current value of an O3DE input channel such as "keyboard_key_alphanumeric_W". */
    float (*get_input)(void* context, const char* channel);
} OcbHostApi;

/* Filled in by the managed runtime. */
typedef struct OcbManagedApi
{
    uint32_t version;
    uint32_t size;

    /* path is a compiled .dll, or a directory of .cs files that is watched and hot reloaded. */
    int32_t (*load_scripts)(const char* path);
    /* properties_json is a flat object of string values, or null. */
    OcbInstance (*create)(OcbEntity entity, const char* type_name, const char* properties_json);
    void (*destroy)(OcbInstance instance);
    int32_t (*set_enabled)(OcbInstance instance, int32_t enabled);
    int32_t (*set_property)(OcbInstance instance, const char* name, const char* value);
    int32_t (*get_property)(OcbInstance instance, const char* name, char* buffer, int32_t capacity);
    /* JSON list of script types and their properties, for editors. Same length rules as get_cvar. */
    int32_t (*describe_types)(char* buffer, int32_t capacity);
    void (*tick)(double now, float delta);
    void (*fixed_tick)(float delta);
    void (*shutdown)(void);
} OcbManagedApi;

/* Managed entry point: OpenCry.Bridge.Initialize. Returns 1 on success. */
typedef int32_t (*OcbInitializeFn)(const OcbHostApi* host, OcbManagedApi* managed);

#ifdef __cplusplus
}
#endif
'''

FILES['Code/Include/OpenCryBridge/OpenCryBridgeBus.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>
#include <OpenCryBridge/OpenCryBridgeTypeIds.h>

#include <AzCore/Component/ComponentBus.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/std/containers/map.h>
#include <AzCore/std/string/string.h>

namespace OpenCryBridge
{
    using PropertyMap = AZStd::map<AZStd::string, AZStd::string>;

    //! The managed runtime, for C++ callers. Main thread only.
    class Requests
    {
    public:
        AZ_RTTI(Requests, RequestsTypeId);
        virtual ~Requests() = default;

        //! False when .NET or the built C# assemblies are missing. The reason is in the log.
        virtual bool IsRunning() const = 0;
        //! Loads a compiled assembly, or a directory of .cs files that is then watched for changes.
        virtual bool LoadScripts(const AZStd::string& path) = 0;
        virtual OcbInstance CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties) = 0;
        virtual void DestroyScript(OcbInstance instance) = 0;
        virtual bool SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetScriptProperty(OcbInstance instance, const AZStd::string& name) const = 0;
        //! JSON list of script classes and their editable properties.
        virtual AZStd::string DescribeScripts() const = 0;
    };
    using Interface = AZ::Interface<Requests>;

    //! The C# script on one entity. Also available to Lua and Script Canvas.
    class CSharpScriptRequests : public AZ::ComponentBus
    {
    public:
        AZ_RTTI(CSharpScriptRequests, CSharpScriptRequestsTypeId);
        virtual ~CSharpScriptRequests() = default;

        virtual bool SetProperty(const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetProperty(const AZStd::string& name) = 0;
    };
    using CSharpScriptRequestBus = AZ::EBus<CSharpScriptRequests>;
} // namespace OpenCryBridge
'''

FILES['Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

namespace OpenCryBridge
{
    inline constexpr const char* SystemComponentTypeId = "{D0128FC3-2A4F-45DE-96F4-EA8EA0319661}";
    inline constexpr const char* CSharpScriptComponentTypeId = "{C1B8D8E8-25BD-40BF-AA15-AF3B5AE30C61}";
    inline constexpr const char* ModuleTypeId = "{C07C6F8E-53D9-4043-A3B2-7BA3C381F935}";
    inline constexpr const char* RequestsTypeId = "{90895E63-7018-4ECE-85C2-13BC729BBBAB}";
    inline constexpr const char* CSharpScriptRequestsTypeId = "{483D4511-BE03-454C-BC18-64D4DD34F8A1}";
} // namespace OpenCryBridge
'''

FILES['Code/Include/OpenHeaders/Detect.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */

/* OPENHEADERS_HAS_X is 1 when the compiler can find X, else 0. Nothing is included here. */
#pragma once

#if __has_include(<3ds.h>)
#define OPENHEADERS_HAS_3DS_H 1
#else
#define OPENHEADERS_HAS_3DS_H 0
#endif
#if __has_include(<aio.h>)
#define OPENHEADERS_HAS_AIO_H 1
#else
#define OPENHEADERS_HAS_AIO_H 0
#endif
#if __has_include(<alloca.h>)
#define OPENHEADERS_HAS_ALLOCA_H 1
#else
#define OPENHEADERS_HAS_ALLOCA_H 0
#endif
#if __has_include(<alsa/asoundlib.h>)
#define OPENHEADERS_HAS_ALSA_ASOUNDLIB_H 1
#else
#define OPENHEADERS_HAS_ALSA_ASOUNDLIB_H 0
#endif
#if __has_include(<AL/alc.h>)
#define OPENHEADERS_HAS_AL_ALC_H 1
#else
#define OPENHEADERS_HAS_AL_ALC_H 0
#endif
#if __has_include(<AL/al.h>)
#define OPENHEADERS_HAS_AL_AL_H 1
#else
#define OPENHEADERS_HAS_AL_AL_H 0
#endif
#if __has_include(<ao/ao.h>)
#define OPENHEADERS_HAS_AO_AO_H 1
#else
#define OPENHEADERS_HAS_AO_AO_H 0
#endif
#if __has_include(<archive.h>)
#define OPENHEADERS_HAS_ARCHIVE_H 1
#else
#define OPENHEADERS_HAS_ARCHIVE_H 0
#endif
#if __has_include(<argp.h>)
#define OPENHEADERS_HAS_ARGP_H 1
#else
#define OPENHEADERS_HAS_ARGP_H 0
#endif
#if __has_include(<arpa/inet.h>)
#define OPENHEADERS_HAS_ARPA_INET_H 1
#else
#define OPENHEADERS_HAS_ARPA_INET_H 0
#endif
#if __has_include(<assert.h>)
#define OPENHEADERS_HAS_ASSERT_H 1
#else
#define OPENHEADERS_HAS_ASSERT_H 0
#endif
#if __has_include(<assimp/cimport.h>)
#define OPENHEADERS_HAS_ASSIMP_CIMPORT_H 1
#else
#define OPENHEADERS_HAS_ASSIMP_CIMPORT_H 0
#endif
#if __has_include(<assimp/Importer.hpp>)
#define OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP 1
#else
#define OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP 0
#endif
#if __has_include(<assimp/scene.h>)
#define OPENHEADERS_HAS_ASSIMP_SCENE_H 1
#else
#define OPENHEADERS_HAS_ASSIMP_SCENE_H 0
#endif
#if __has_include(<asterisk.h>)
#define OPENHEADERS_HAS_ASTERISK_H 1
#else
#define OPENHEADERS_HAS_ASTERISK_H 0
#endif
#if __has_include(<audioclient.h>)
#define OPENHEADERS_HAS_AUDIOCLIENT_H 1
#else
#define OPENHEADERS_HAS_AUDIOCLIENT_H 0
#endif
#if __has_include(<avro.h>)
#define OPENHEADERS_HAS_AVRO_H 1
#else
#define OPENHEADERS_HAS_AVRO_H 0
#endif
#if __has_include(<bitcoin/block.h>)
#define OPENHEADERS_HAS_BITCOIN_BLOCK_H 1
#else
#define OPENHEADERS_HAS_BITCOIN_BLOCK_H 0
#endif
#if __has_include(<box2d/box2d.h>)
#define OPENHEADERS_HAS_BOX2D_BOX2D_H 1
#else
#define OPENHEADERS_HAS_BOX2D_BOX2D_H 0
#endif
#if __has_include(<bson/bson.h>)
#define OPENHEADERS_HAS_BSON_BSON_H 1
#else
#define OPENHEADERS_HAS_BSON_BSON_H 0
#endif
#if __has_include(<btBulletCollisionCommon.h>)
#define OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H 1
#else
#define OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H 0
#endif
#if __has_include(<btBulletDynamicsCommon.h>)
#define OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H 1
#else
#define OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H 0
#endif
#if __has_include(<cairo/cairo.h>)
#define OPENHEADERS_HAS_CAIRO_CAIRO_H 1
#else
#define OPENHEADERS_HAS_CAIRO_CAIRO_H 0
#endif
#if __has_include(<cairo/cairo-pdf.h>)
#define OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H 1
#else
#define OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H 0
#endif
#if __has_include(<cbor.h>)
#define OPENHEADERS_HAS_CBOR_H 1
#else
#define OPENHEADERS_HAS_CBOR_H 0
#endif
#if __has_include(<chipmunk/chipmunk.h>)
#define OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H 1
#else
#define OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H 0
#endif
#if __has_include(<ch.h>)
#define OPENHEADERS_HAS_CH_H 1
#else
#define OPENHEADERS_HAS_CH_H 0
#endif
#if __has_include(<CL/cl.h>)
#define OPENHEADERS_HAS_CL_CL_H 1
#else
#define OPENHEADERS_HAS_CL_CL_H 0
#endif
#if __has_include(<codec2/codec2.h>)
#define OPENHEADERS_HAS_CODEC2_CODEC2_H 1
#else
#define OPENHEADERS_HAS_CODEC2_CODEC2_H 0
#endif
#if __has_include(<commdlg.h>)
#define OPENHEADERS_HAS_COMMDLG_H 1
#else
#define OPENHEADERS_HAS_COMMDLG_H 0
#endif
#if __has_include(<complex.h>)
#define OPENHEADERS_HAS_COMPLEX_H 1
#else
#define OPENHEADERS_HAS_COMPLEX_H 0
#endif
#if __has_include(<contiki.h>)
#define OPENHEADERS_HAS_CONTIKI_H 1
#else
#define OPENHEADERS_HAS_CONTIKI_H 0
#endif
#if __has_include(<cpio.h>)
#define OPENHEADERS_HAS_CPIO_H 1
#else
#define OPENHEADERS_HAS_CPIO_H 0
#endif
#if __has_include(<cs104_connection.h>)
#define OPENHEADERS_HAS_CS104_CONNECTION_H 1
#else
#define OPENHEADERS_HAS_CS104_CONNECTION_H 0
#endif
#if __has_include(<csp/csp.h>)
#define OPENHEADERS_HAS_CSP_CSP_H 1
#else
#define OPENHEADERS_HAS_CSP_CSP_H 0
#endif
#if __has_include(<ctype.h>)
#define OPENHEADERS_HAS_CTYPE_H 1
#else
#define OPENHEADERS_HAS_CTYPE_H 0
#endif
#if __has_include(<cuda_runtime.h>)
#define OPENHEADERS_HAS_CUDA_RUNTIME_H 1
#else
#define OPENHEADERS_HAS_CUDA_RUNTIME_H 0
#endif
#if __has_include(<cups/cups.h>)
#define OPENHEADERS_HAS_CUPS_CUPS_H 1
#else
#define OPENHEADERS_HAS_CUPS_CUPS_H 0
#endif
#if __has_include(<curl/curl.h>)
#define OPENHEADERS_HAS_CURL_CURL_H 1
#else
#define OPENHEADERS_HAS_CURL_CURL_H 0
#endif
#if __has_include(<d3d11.h>)
#define OPENHEADERS_HAS_D3D11_H 1
#else
#define OPENHEADERS_HAS_D3D11_H 0
#endif
#if __has_include(<d3d9.h>)
#define OPENHEADERS_HAS_D3D9_H 1
#else
#define OPENHEADERS_HAS_D3D9_H 0
#endif
#if __has_include(<dcmtk/dcmdata/dctk.h>)
#define OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H 1
#else
#define OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H 0
#endif
#if __has_include(<dirent.h>)
#define OPENHEADERS_HAS_DIRENT_H 1
#else
#define OPENHEADERS_HAS_DIRENT_H 0
#endif
#if __has_include(<dlfcn.h>)
#define OPENHEADERS_HAS_DLFCN_H 1
#else
#define OPENHEADERS_HAS_DLFCN_H 0
#endif
#if __has_include(<dos.h>)
#define OPENHEADERS_HAS_DOS_H 1
#else
#define OPENHEADERS_HAS_DOS_H 0
#endif
#if __has_include(<dpkg/dpkg.h>)
#define OPENHEADERS_HAS_DPKG_DPKG_H 1
#else
#define OPENHEADERS_HAS_DPKG_DPKG_H 0
#endif
#if __has_include(<dsound.h>)
#define OPENHEADERS_HAS_DSOUND_H 1
#else
#define OPENHEADERS_HAS_DSOUND_H 0
#endif
#if __has_include(<dxgi.h>)
#define OPENHEADERS_HAS_DXGI_H 1
#else
#define OPENHEADERS_HAS_DXGI_H 0
#endif
#if __has_include(<EnergyPlus/api/runtime.h>)
#define OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H 1
#else
#define OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H 0
#endif
#if __has_include(<enet/enet.h>)
#define OPENHEADERS_HAS_ENET_ENET_H 1
#else
#define OPENHEADERS_HAS_ENET_ENET_H 0
#endif
#if __has_include(<errno.h>)
#define OPENHEADERS_HAS_ERRNO_H 1
#else
#define OPENHEADERS_HAS_ERRNO_H 0
#endif
#if __has_include(<ethercat.h>)
#define OPENHEADERS_HAS_ETHERCAT_H 1
#else
#define OPENHEADERS_HAS_ETHERCAT_H 0
#endif
#if __has_include(<expat.h>)
#define OPENHEADERS_HAS_EXPAT_H 1
#else
#define OPENHEADERS_HAS_EXPAT_H 0
#endif
#if __has_include(<ext2fs/ext2fs.h>)
#define OPENHEADERS_HAS_EXT2FS_EXT2FS_H 1
#else
#define OPENHEADERS_HAS_EXT2FS_EXT2FS_H 0
#endif
#if __has_include(<fcntl.h>)
#define OPENHEADERS_HAS_FCNTL_H 1
#else
#define OPENHEADERS_HAS_FCNTL_H 0
#endif
#if __has_include(<fenv.h>)
#define OPENHEADERS_HAS_FENV_H 1
#else
#define OPENHEADERS_HAS_FENV_H 0
#endif
#if __has_include(<FLAC/all.h>)
#define OPENHEADERS_HAS_FLAC_ALL_H 1
#else
#define OPENHEADERS_HAS_FLAC_ALL_H 0
#endif
#if __has_include(<flatpak/flatpak.h>)
#define OPENHEADERS_HAS_FLATPAK_FLATPAK_H 1
#else
#define OPENHEADERS_HAS_FLATPAK_FLATPAK_H 0
#endif
#if __has_include(<float.h>)
#define OPENHEADERS_HAS_FLOAT_H 1
#else
#define OPENHEADERS_HAS_FLOAT_H 0
#endif
#if __has_include(<fmod.h>)
#define OPENHEADERS_HAS_FMOD_H 1
#else
#define OPENHEADERS_HAS_FMOD_H 0
#endif
#if __has_include(<fmtmsg.h>)
#define OPENHEADERS_HAS_FMTMSG_H 1
#else
#define OPENHEADERS_HAS_FMTMSG_H 0
#endif
#if __has_include(<fnmatch.h>)
#define OPENHEADERS_HAS_FNMATCH_H 1
#else
#define OPENHEADERS_HAS_FNMATCH_H 0
#endif
#if __has_include(<FreeRTOS.h>)
#define OPENHEADERS_HAS_FREERTOS_H 1
#else
#define OPENHEADERS_HAS_FREERTOS_H 0
#endif
#if __has_include(<ft2build.h>)
#define OPENHEADERS_HAS_FT2BUILD_H 1
#else
#define OPENHEADERS_HAS_FT2BUILD_H 0
#endif
#if __has_include(<ftw.h>)
#define OPENHEADERS_HAS_FTW_H 1
#else
#define OPENHEADERS_HAS_FTW_H 0
#endif
#if __has_include(<fuse3/fuse.h>)
#define OPENHEADERS_HAS_FUSE3_FUSE_H 1
#else
#define OPENHEADERS_HAS_FUSE3_FUSE_H 0
#endif
#if __has_include(<gb/gb.h>)
#define OPENHEADERS_HAS_GB_GB_H 1
#else
#define OPENHEADERS_HAS_GB_GB_H 0
#endif
#if __has_include(<gdal.h>)
#define OPENHEADERS_HAS_GDAL_H 1
#else
#define OPENHEADERS_HAS_GDAL_H 0
#endif
#if __has_include(<gd.h>)
#define OPENHEADERS_HAS_GD_H 1
#else
#define OPENHEADERS_HAS_GD_H 0
#endif
#if __has_include(<geos_c.h>)
#define OPENHEADERS_HAS_GEOS_C_H 1
#else
#define OPENHEADERS_HAS_GEOS_C_H 0
#endif
#if __has_include(<getopt.h>)
#define OPENHEADERS_HAS_GETOPT_H 1
#else
#define OPENHEADERS_HAS_GETOPT_H 0
#endif
#if __has_include(<GLFW/glfw3.h>)
#define OPENHEADERS_HAS_GLFW_GLFW3_H 1
#else
#define OPENHEADERS_HAS_GLFW_GLFW3_H 0
#endif
#if __has_include(<glib.h>)
#define OPENHEADERS_HAS_GLIB_H 1
#else
#define OPENHEADERS_HAS_GLIB_H 0
#endif
#if __has_include(<glob.h>)
#define OPENHEADERS_HAS_GLOB_H 1
#else
#define OPENHEADERS_HAS_GLOB_H 0
#endif
#if __has_include(<GL/glext.h>)
#define OPENHEADERS_HAS_GL_GLEXT_H 1
#else
#define OPENHEADERS_HAS_GL_GLEXT_H 0
#endif
#if __has_include(<GL/glu.h>)
#define OPENHEADERS_HAS_GL_GLU_H 1
#else
#define OPENHEADERS_HAS_GL_GLU_H 0
#endif
#if __has_include(<GL/gl.h>)
#define OPENHEADERS_HAS_GL_GL_H 1
#else
#define OPENHEADERS_HAS_GL_GL_H 0
#endif
#if __has_include(<gnunet/gnunet_util_lib.h>)
#define OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H 1
#else
#define OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H 0
#endif
#if __has_include(<gnuradio/fft/fft.h>)
#define OPENHEADERS_HAS_GNURADIO_FFT_FFT_H 1
#else
#define OPENHEADERS_HAS_GNURADIO_FFT_FFT_H 0
#endif
#if __has_include(<gromacs/trajectory/trajectoryframe.h>)
#define OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H 1
#else
#define OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H 0
#endif
#if __has_include(<grp.h>)
#define OPENHEADERS_HAS_GRP_H 1
#else
#define OPENHEADERS_HAS_GRP_H 0
#endif
#if __has_include(<gsm/gsm.h>)
#define OPENHEADERS_HAS_GSM_GSM_H 1
#else
#define OPENHEADERS_HAS_GSM_GSM_H 0
#endif
#if __has_include(<gtk/gtk.h>)
#define OPENHEADERS_HAS_GTK_GTK_H 1
#else
#define OPENHEADERS_HAS_GTK_GTK_H 0
#endif
#if __has_include(<gz/sim/Server.hh>)
#define OPENHEADERS_HAS_GZ_SIM_SERVER_HH 1
#else
#define OPENHEADERS_HAS_GZ_SIM_SERVER_HH 0
#endif
#if __has_include(<hb.h>)
#define OPENHEADERS_HAS_HB_H 1
#else
#define OPENHEADERS_HAS_HB_H 0
#endif
#if __has_include(<htslib/faidx.h>)
#define OPENHEADERS_HAS_HTSLIB_FAIDX_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_FAIDX_H 0
#endif
#if __has_include(<htslib/sam.h>)
#define OPENHEADERS_HAS_HTSLIB_SAM_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_SAM_H 0
#endif
#if __has_include(<htslib/vcf.h>)
#define OPENHEADERS_HAS_HTSLIB_VCF_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_VCF_H 0
#endif
#if __has_include(<iconv.h>)
#define OPENHEADERS_HAS_ICONV_H 1
#else
#define OPENHEADERS_HAS_ICONV_H 0
#endif
#if __has_include(<iec61850_client.h>)
#define OPENHEADERS_HAS_IEC61850_CLIENT_H 1
#else
#define OPENHEADERS_HAS_IEC61850_CLIENT_H 0
#endif
#if __has_include(<imgui.h>)
#define OPENHEADERS_HAS_IMGUI_H 1
#else
#define OPENHEADERS_HAS_IMGUI_H 0
#endif
#if __has_include(<imgui_impl_opengl3.h>)
#define OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H 1
#else
#define OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H 0
#endif
#if __has_include(<imgui_impl_win32.h>)
#define OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H 1
#else
#define OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H 0
#endif
#if __has_include(<immintrin.h>)
#define OPENHEADERS_HAS_IMMINTRIN_H 1
#else
#define OPENHEADERS_HAS_IMMINTRIN_H 0
#endif
#if __has_include(<inttypes.h>)
#define OPENHEADERS_HAS_INTTYPES_H 1
#else
#define OPENHEADERS_HAS_INTTYPES_H 0
#endif
#if __has_include(<iso646.h>)
#define OPENHEADERS_HAS_ISO646_H 1
#else
#define OPENHEADERS_HAS_ISO646_H 0
#endif
#if __has_include(<itkImage.h>)
#define OPENHEADERS_HAS_ITKIMAGE_H 1
#else
#define OPENHEADERS_HAS_ITKIMAGE_H 0
#endif
#if __has_include(<jack/jack.h>)
#define OPENHEADERS_HAS_JACK_JACK_H 1
#else
#define OPENHEADERS_HAS_JACK_JACK_H 0
#endif
#if __has_include(<jpeglib.h>)
#define OPENHEADERS_HAS_JPEGLIB_H 1
#else
#define OPENHEADERS_HAS_JPEGLIB_H 0
#endif
#if __has_include(<json-c/json.h>)
#define OPENHEADERS_HAS_JSON_C_JSON_H 1
#else
#define OPENHEADERS_HAS_JSON_C_JSON_H 0
#endif
#if __has_include(<kernel.h>)
#define OPENHEADERS_HAS_KERNEL_H 1
#else
#define OPENHEADERS_HAS_KERNEL_H 0
#endif
#if __has_include(<ladspa.h>)
#define OPENHEADERS_HAS_LADSPA_H 1
#else
#define OPENHEADERS_HAS_LADSPA_H 0
#endif
#if __has_include(<langinfo.h>)
#define OPENHEADERS_HAS_LANGINFO_H 1
#else
#define OPENHEADERS_HAS_LANGINFO_H 0
#endif
#if __has_include(<lauxlib.h>)
#define OPENHEADERS_HAS_LAUXLIB_H 1
#else
#define OPENHEADERS_HAS_LAUXLIB_H 0
#endif
#if __has_include(<leptonica/allheaders.h>)
#define OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H 1
#else
#define OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H 0
#endif
#if __has_include(<lib3mf.h>)
#define OPENHEADERS_HAS_LIB3MF_H 1
#else
#define OPENHEADERS_HAS_LIB3MF_H 0
#endif
#if __has_include(<libavcodec/avcodec.h>)
#define OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H 1
#else
#define OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H 0
#endif
#if __has_include(<libavformat/avformat.h>)
#define OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H 1
#else
#define OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H 0
#endif
#if __has_include(<libdragon.h>)
#define OPENHEADERS_HAS_LIBDRAGON_H 1
#else
#define OPENHEADERS_HAS_LIBDRAGON_H 0
#endif
#if __has_include(<libgen.h>)
#define OPENHEADERS_HAS_LIBGEN_H 1
#else
#define OPENHEADERS_HAS_LIBGEN_H 0
#endif
#if __has_include(<libircclient.h>)
#define OPENHEADERS_HAS_LIBIRCCLIENT_H 1
#else
#define OPENHEADERS_HAS_LIBIRCCLIENT_H 0
#endif
#if __has_include(<liblas/capi/liblas.h>)
#define OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H 1
#else
#define OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H 0
#endif
#if __has_include(<libnova/libnova.h>)
#define OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H 1
#else
#define OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H 0
#endif
#if __has_include(<libraw/libraw.h>)
#define OPENHEADERS_HAS_LIBRAW_LIBRAW_H 1
#else
#define OPENHEADERS_HAS_LIBRAW_LIBRAW_H 0
#endif
#if __has_include(<libswscale/swscale.h>)
#define OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H 1
#else
#define OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H 0
#endif
#if __has_include(<libvirt/libvirt.h>)
#define OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H 1
#else
#define OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H 0
#endif
#if __has_include(<libxml/parser.h>)
#define OPENHEADERS_HAS_LIBXML_PARSER_H 1
#else
#define OPENHEADERS_HAS_LIBXML_PARSER_H 0
#endif
#if __has_include(<libzfs.h>)
#define OPENHEADERS_HAS_LIBZFS_H 1
#else
#define OPENHEADERS_HAS_LIBZFS_H 0
#endif
#if __has_include(<limits.h>)
#define OPENHEADERS_HAS_LIMITS_H 1
#else
#define OPENHEADERS_HAS_LIMITS_H 0
#endif
#if __has_include(<locale.h>)
#define OPENHEADERS_HAS_LOCALE_H 1
#else
#define OPENHEADERS_HAS_LOCALE_H 0
#endif
#if __has_include(<lualib.h>)
#define OPENHEADERS_HAS_LUALIB_H 1
#else
#define OPENHEADERS_HAS_LUALIB_H 0
#endif
#if __has_include(<lua.h>)
#define OPENHEADERS_HAS_LUA_H 1
#else
#define OPENHEADERS_HAS_LUA_H 0
#endif
#if __has_include(<lv2/core/lv2.h>)
#define OPENHEADERS_HAS_LV2_CORE_LV2_H 1
#else
#define OPENHEADERS_HAS_LV2_CORE_LV2_H 0
#endif
#if __has_include(<MagickWand/MagickWand.h>)
#define OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H 1
#else
#define OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H 0
#endif
#if __has_include(<malloc.h>)
#define OPENHEADERS_HAS_MALLOC_H 1
#else
#define OPENHEADERS_HAS_MALLOC_H 0
#endif
#if __has_include(<mapserver/mapserver.h>)
#define OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H 1
#else
#define OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H 0
#endif
#if __has_include(<math.h>)
#define OPENHEADERS_HAS_MATH_H 1
#else
#define OPENHEADERS_HAS_MATH_H 0
#endif
#if __has_include(<memory.h>)
#define OPENHEADERS_HAS_MEMORY_H 1
#else
#define OPENHEADERS_HAS_MEMORY_H 0
#endif
#if __has_include(<miniz.h>)
#define OPENHEADERS_HAS_MINIZ_H 1
#else
#define OPENHEADERS_HAS_MINIZ_H 0
#endif
#if __has_include(<mmsystem.h>)
#define OPENHEADERS_HAS_MMSYSTEM_H 1
#else
#define OPENHEADERS_HAS_MMSYSTEM_H 0
#endif
#if __has_include(<modbus/modbus.h>)
#define OPENHEADERS_HAS_MODBUS_MODBUS_H 1
#else
#define OPENHEADERS_HAS_MODBUS_MODBUS_H 0
#endif
#if __has_include(<monetary.h>)
#define OPENHEADERS_HAS_MONETARY_H 1
#else
#define OPENHEADERS_HAS_MONETARY_H 0
#endif
#if __has_include(<mono/metadata/assembly.h>)
#define OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H 1
#else
#define OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H 0
#endif
#if __has_include(<mpg123.h>)
#define OPENHEADERS_HAS_MPG123_H 1
#else
#define OPENHEADERS_HAS_MPG123_H 0
#endif
#if __has_include(<mqueue.h>)
#define OPENHEADERS_HAS_MQUEUE_H 1
#else
#define OPENHEADERS_HAS_MQUEUE_H 0
#endif
#if __has_include(<msgpack.h>)
#define OPENHEADERS_HAS_MSGPACK_H 1
#else
#define OPENHEADERS_HAS_MSGPACK_H 0
#endif
#if __has_include(<mujoco/mjdata.h>)
#define OPENHEADERS_HAS_MUJOCO_MJDATA_H 1
#else
#define OPENHEADERS_HAS_MUJOCO_MJDATA_H 0
#endif
#if __has_include(<mupdf/fitz.h>)
#define OPENHEADERS_HAS_MUPDF_FITZ_H 1
#else
#define OPENHEADERS_HAS_MUPDF_FITZ_H 0
#endif
#if __has_include(<mxnet/c_api.h>)
#define OPENHEADERS_HAS_MXNET_C_API_H 1
#else
#define OPENHEADERS_HAS_MXNET_C_API_H 0
#endif
#if __has_include(<ndbm.h>)
#define OPENHEADERS_HAS_NDBM_H 1
#else
#define OPENHEADERS_HAS_NDBM_H 0
#endif
#if __has_include(<nds.h>)
#define OPENHEADERS_HAS_NDS_H 1
#else
#define OPENHEADERS_HAS_NDS_H 0
#endif
#if __has_include(<netdb.h>)
#define OPENHEADERS_HAS_NETDB_H 1
#else
#define OPENHEADERS_HAS_NETDB_H 0
#endif
#if __has_include(<netinet/in.h>)
#define OPENHEADERS_HAS_NETINET_IN_H 1
#else
#define OPENHEADERS_HAS_NETINET_IN_H 0
#endif
#if __has_include(<netinet/ip.h>)
#define OPENHEADERS_HAS_NETINET_IP_H 1
#else
#define OPENHEADERS_HAS_NETINET_IP_H 0
#endif
#if __has_include(<netinet/tcp.h>)
#define OPENHEADERS_HAS_NETINET_TCP_H 1
#else
#define OPENHEADERS_HAS_NETINET_TCP_H 0
#endif
#if __has_include(<net/if.h>)
#define OPENHEADERS_HAS_NET_IF_H 1
#else
#define OPENHEADERS_HAS_NET_IF_H 0
#endif
#if __has_include(<nl_types.h>)
#define OPENHEADERS_HAS_NL_TYPES_H 1
#else
#define OPENHEADERS_HAS_NL_TYPES_H 0
#endif
#if __has_include(<ntfs-3g/volume.h>)
#define OPENHEADERS_HAS_NTFS_3G_VOLUME_H 1
#else
#define OPENHEADERS_HAS_NTFS_3G_VOLUME_H 0
#endif
#if __has_include(<nuklear.h>)
#define OPENHEADERS_HAS_NUKLEAR_H 1
#else
#define OPENHEADERS_HAS_NUKLEAR_H 0
#endif
#if __has_include(<ode/ode.h>)
#define OPENHEADERS_HAS_ODE_ODE_H 1
#else
#define OPENHEADERS_HAS_ODE_ODE_H 0
#endif
#if __has_include(<ogc/gx.h>)
#define OPENHEADERS_HAS_OGC_GX_H 1
#else
#define OPENHEADERS_HAS_OGC_GX_H 0
#endif
#if __has_include(<ogr_api.h>)
#define OPENHEADERS_HAS_OGR_API_H 1
#else
#define OPENHEADERS_HAS_OGR_API_H 0
#endif
#if __has_include(<ompl/base/StateSpace.h>)
#define OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H 1
#else
#define OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H 0
#endif
#if __has_include(<onnxruntime_c_api.h>)
#define OPENHEADERS_HAS_ONNXRUNTIME_C_API_H 1
#else
#define OPENHEADERS_HAS_ONNXRUNTIME_C_API_H 0
#endif
#if __has_include(<open62541/server.h>)
#define OPENHEADERS_HAS_OPEN62541_SERVER_H 1
#else
#define OPENHEADERS_HAS_OPEN62541_SERVER_H 0
#endif
#if __has_include(<opencv2/core.hpp>)
#define OPENHEADERS_HAS_OPENCV2_CORE_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_CORE_HPP 0
#endif
#if __has_include(<opencv2/highgui.hpp>)
#define OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP 0
#endif
#if __has_include(<opencv2/imgproc.hpp>)
#define OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP 0
#endif
#if __has_include(<opendnp3/DNP3Manager.h>)
#define OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H 1
#else
#define OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H 0
#endif
#if __has_include(<openslide/openslide.h>)
#define OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H 1
#else
#define OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H 0
#endif
#if __has_include(<openssl/ssl.h>)
#define OPENHEADERS_HAS_OPENSSL_SSL_H 1
#else
#define OPENHEADERS_HAS_OPENSSL_SSL_H 0
#endif
#if __has_include(<opus/opus.h>)
#define OPENHEADERS_HAS_OPUS_OPUS_H 1
#else
#define OPENHEADERS_HAS_OPUS_OPUS_H 0
#endif
#if __has_include(<ortp/ortp.h>)
#define OPENHEADERS_HAS_ORTP_ORTP_H 1
#else
#define OPENHEADERS_HAS_ORTP_ORTP_H 0
#endif
#if __has_include(<ostree-1/ostree.h>)
#define OPENHEADERS_HAS_OSTREE_1_OSTREE_H 1
#else
#define OPENHEADERS_HAS_OSTREE_1_OSTREE_H 0
#endif
#if __has_include(<paper.h>)
#define OPENHEADERS_HAS_PAPER_H 1
#else
#define OPENHEADERS_HAS_PAPER_H 0
#endif
#if __has_include(<pcre2.h>)
#define OPENHEADERS_HAS_PCRE2_H 1
#else
#define OPENHEADERS_HAS_PCRE2_H 0
#endif
#if __has_include(<pHash.h>)
#define OPENHEADERS_HAS_PHASH_H 1
#else
#define OPENHEADERS_HAS_PHASH_H 0
#endif
#if __has_include(<physfs.h>)
#define OPENHEADERS_HAS_PHYSFS_H 1
#else
#define OPENHEADERS_HAS_PHYSFS_H 0
#endif
#if __has_include(<pnet_api.h>)
#define OPENHEADERS_HAS_PNET_API_H 1
#else
#define OPENHEADERS_HAS_PNET_API_H 0
#endif
#if __has_include(<png.h>)
#define OPENHEADERS_HAS_PNG_H 1
#else
#define OPENHEADERS_HAS_PNG_H 0
#endif
#if __has_include(<podofo/podofo.h>)
#define OPENHEADERS_HAS_PODOFO_PODOFO_H 1
#else
#define OPENHEADERS_HAS_PODOFO_PODOFO_H 0
#endif
#if __has_include(<poll.h>)
#define OPENHEADERS_HAS_POLL_H 1
#else
#define OPENHEADERS_HAS_POLL_H 0
#endif
#if __has_include(<poppler/cpp/poppler-document.h>)
#define OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H 1
#else
#define OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H 0
#endif
#if __has_include(<portaudio.h>)
#define OPENHEADERS_HAS_PORTAUDIO_H 1
#else
#define OPENHEADERS_HAS_PORTAUDIO_H 0
#endif
#if __has_include(<proj.h>)
#define OPENHEADERS_HAS_PROJ_H 1
#else
#define OPENHEADERS_HAS_PROJ_H 0
#endif
#if __has_include(<protobuf-c/protobuf-c.h>)
#define OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H 1
#else
#define OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H 0
#endif
#if __has_include(<pthread.h>)
#define OPENHEADERS_HAS_PTHREAD_H 1
#else
#define OPENHEADERS_HAS_PTHREAD_H 0
#endif
#if __has_include(<pulse/simple.h>)
#define OPENHEADERS_HAS_PULSE_SIMPLE_H 1
#else
#define OPENHEADERS_HAS_PULSE_SIMPLE_H 0
#endif
#if __has_include(<pwd.h>)
#define OPENHEADERS_HAS_PWD_H 1
#else
#define OPENHEADERS_HAS_PWD_H 0
#endif
#if __has_include(<Python.h>)
#define OPENHEADERS_HAS_PYTHON_H 1
#else
#define OPENHEADERS_HAS_PYTHON_H 0
#endif
#if __has_include(<qemu-plugin.h>)
#define OPENHEADERS_HAS_QEMU_PLUGIN_H 1
#else
#define OPENHEADERS_HAS_QEMU_PLUGIN_H 0
#endif
#if __has_include(<quest.h>)
#define OPENHEADERS_HAS_QUEST_H 1
#else
#define OPENHEADERS_HAS_QUEST_H 0
#endif
#if __has_include(<queue.h>)
#define OPENHEADERS_HAS_QUEUE_H 1
#else
#define OPENHEADERS_HAS_QUEUE_H 0
#endif
#if __has_include(<rclcpp/rclcpp.hpp>)
#define OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP 1
#else
#define OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP 0
#endif
#if __has_include(<regex.h>)
#define OPENHEADERS_HAS_REGEX_H 1
#else
#define OPENHEADERS_HAS_REGEX_H 0
#endif
#if __has_include(<rpc.h>)
#define OPENHEADERS_HAS_RPC_H 1
#else
#define OPENHEADERS_HAS_RPC_H 0
#endif
#if __has_include(<rpm/rpmlib.h>)
#define OPENHEADERS_HAS_RPM_RPMLIB_H 1
#else
#define OPENHEADERS_HAS_RPM_RPMLIB_H 0
#endif
#if __has_include(<rtai.h>)
#define OPENHEADERS_HAS_RTAI_H 1
#else
#define OPENHEADERS_HAS_RTAI_H 0
#endif
#if __has_include(<rtdm/rtdm.h>)
#define OPENHEADERS_HAS_RTDM_RTDM_H 1
#else
#define OPENHEADERS_HAS_RTDM_RTDM_H 0
#endif
#if __has_include(<rtems.h>)
#define OPENHEADERS_HAS_RTEMS_H 1
#else
#define OPENHEADERS_HAS_RTEMS_H 0
#endif
#if __has_include(<rubberband/RubberBandStretcher.h>)
#define OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H 1
#else
#define OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H 0
#endif
#if __has_include(<samplerate.h>)
#define OPENHEADERS_HAS_SAMPLERATE_H 1
#else
#define OPENHEADERS_HAS_SAMPLERATE_H 0
#endif
#if __has_include(<sched.h>)
#define OPENHEADERS_HAS_SCHED_H 1
#else
#define OPENHEADERS_HAS_SCHED_H 0
#endif
#if __has_include(<SDL2/SDL.h>)
#define OPENHEADERS_HAS_SDL2_SDL_H 1
#else
#define OPENHEADERS_HAS_SDL2_SDL_H 0
#endif
#if __has_include(<search.h>)
#define OPENHEADERS_HAS_SEARCH_H 1
#else
#define OPENHEADERS_HAS_SEARCH_H 0
#endif
#if __has_include(<secp256k1.h>)
#define OPENHEADERS_HAS_SECP256K1_H 1
#else
#define OPENHEADERS_HAS_SECP256K1_H 0
#endif
#if __has_include(<semaphore.h>)
#define OPENHEADERS_HAS_SEMAPHORE_H 1
#else
#define OPENHEADERS_HAS_SEMAPHORE_H 0
#endif
#if __has_include(<semphr.h>)
#define OPENHEADERS_HAS_SEMPHR_H 1
#else
#define OPENHEADERS_HAS_SEMPHR_H 0
#endif
#if __has_include(<setjmp.h>)
#define OPENHEADERS_HAS_SETJMP_H 1
#else
#define OPENHEADERS_HAS_SETJMP_H 0
#endif
#if __has_include(<SGP4.h>)
#define OPENHEADERS_HAS_SGP4_H 1
#else
#define OPENHEADERS_HAS_SGP4_H 0
#endif
#if __has_include(<shapefil.h>)
#define OPENHEADERS_HAS_SHAPEFIL_H 1
#else
#define OPENHEADERS_HAS_SHAPEFIL_H 0
#endif
#if __has_include(<shellapi.h>)
#define OPENHEADERS_HAS_SHELLAPI_H 1
#else
#define OPENHEADERS_HAS_SHELLAPI_H 0
#endif
#if __has_include(<shlobj.h>)
#define OPENHEADERS_HAS_SHLOBJ_H 1
#else
#define OPENHEADERS_HAS_SHLOBJ_H 0
#endif
#if __has_include(<signal.h>)
#define OPENHEADERS_HAS_SIGNAL_H 1
#else
#define OPENHEADERS_HAS_SIGNAL_H 0
#endif
#if __has_include(<SLES/OpenSLES.h>)
#define OPENHEADERS_HAS_SLES_OPENSLES_H 1
#else
#define OPENHEADERS_HAS_SLES_OPENSLES_H 0
#endif
#if __has_include(<snapd-glib/snapd-glib.h>)
#define OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H 1
#else
#define OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H 0
#endif
#if __has_include(<sndfile.h>)
#define OPENHEADERS_HAS_SNDFILE_H 1
#else
#define OPENHEADERS_HAS_SNDFILE_H 0
#endif
#if __has_include(<SoapySDR/Device.h>)
#define OPENHEADERS_HAS_SOAPYSDR_DEVICE_H 1
#else
#define OPENHEADERS_HAS_SOAPYSDR_DEVICE_H 0
#endif
#if __has_include(<sodium.h>)
#define OPENHEADERS_HAS_SODIUM_H 1
#else
#define OPENHEADERS_HAS_SODIUM_H 0
#endif
#if __has_include(<sofia-sip/sip.h>)
#define OPENHEADERS_HAS_SOFIA_SIP_SIP_H 1
#else
#define OPENHEADERS_HAS_SOFIA_SIP_SIP_H 0
#endif
#if __has_include(<solv/solver.h>)
#define OPENHEADERS_HAS_SOLV_SOLVER_H 1
#else
#define OPENHEADERS_HAS_SOLV_SOLVER_H 0
#endif
#if __has_include(<sosi.h>)
#define OPENHEADERS_HAS_SOSI_H 1
#else
#define OPENHEADERS_HAS_SOSI_H 0
#endif
#if __has_include(<soundtouch/SoundTouch.h>)
#define OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H 1
#else
#define OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H 0
#endif
#if __has_include(<spawn.h>)
#define OPENHEADERS_HAS_SPAWN_H 1
#else
#define OPENHEADERS_HAS_SPAWN_H 0
#endif
#if __has_include(<speex/speex.h>)
#define OPENHEADERS_HAS_SPEEX_SPEEX_H 1
#else
#define OPENHEADERS_HAS_SPEEX_SPEEX_H 0
#endif
#if __has_include(<sqlite3.h>)
#define OPENHEADERS_HAS_SQLITE3_H 1
#else
#define OPENHEADERS_HAS_SQLITE3_H 0
#endif
#if __has_include(<stb_image.h>)
#define OPENHEADERS_HAS_STB_IMAGE_H 1
#else
#define OPENHEADERS_HAS_STB_IMAGE_H 0
#endif
#if __has_include(<stb_image_write.h>)
#define OPENHEADERS_HAS_STB_IMAGE_WRITE_H 1
#else
#define OPENHEADERS_HAS_STB_IMAGE_WRITE_H 0
#endif
#if __has_include(<stdalign.h>)
#define OPENHEADERS_HAS_STDALIGN_H 1
#else
#define OPENHEADERS_HAS_STDALIGN_H 0
#endif
#if __has_include(<stdarg.h>)
#define OPENHEADERS_HAS_STDARG_H 1
#else
#define OPENHEADERS_HAS_STDARG_H 0
#endif
#if __has_include(<stdatomic.h>)
#define OPENHEADERS_HAS_STDATOMIC_H 1
#else
#define OPENHEADERS_HAS_STDATOMIC_H 0
#endif
#if __has_include(<stdbool.h>)
#define OPENHEADERS_HAS_STDBOOL_H 1
#else
#define OPENHEADERS_HAS_STDBOOL_H 0
#endif
#if __has_include(<stddef.h>)
#define OPENHEADERS_HAS_STDDEF_H 1
#else
#define OPENHEADERS_HAS_STDDEF_H 0
#endif
#if __has_include(<stdint.h>)
#define OPENHEADERS_HAS_STDINT_H 1
#else
#define OPENHEADERS_HAS_STDINT_H 0
#endif
#if __has_include(<stdio.h>)
#define OPENHEADERS_HAS_STDIO_H 1
#else
#define OPENHEADERS_HAS_STDIO_H 0
#endif
#if __has_include(<stdlib.h>)
#define OPENHEADERS_HAS_STDLIB_H 1
#else
#define OPENHEADERS_HAS_STDLIB_H 0
#endif
#if __has_include(<stdnoreturn.h>)
#define OPENHEADERS_HAS_STDNORETURN_H 1
#else
#define OPENHEADERS_HAS_STDNORETURN_H 0
#endif
#if __has_include(<strings.h>)
#define OPENHEADERS_HAS_STRINGS_H 1
#else
#define OPENHEADERS_HAS_STRINGS_H 0
#endif
#if __has_include(<string.h>)
#define OPENHEADERS_HAS_STRING_H 1
#else
#define OPENHEADERS_HAS_STRING_H 0
#endif
#if __has_include(<strophe.h>)
#define OPENHEADERS_HAS_STROPHE_H 1
#else
#define OPENHEADERS_HAS_STROPHE_H 0
#endif
#if __has_include(<stropts.h>)
#define OPENHEADERS_HAS_STROPTS_H 1
#else
#define OPENHEADERS_HAS_STROPTS_H 0
#endif
#if __has_include(<switch.h>)
#define OPENHEADERS_HAS_SWITCH_H 1
#else
#define OPENHEADERS_HAS_SWITCH_H 0
#endif
#if __has_include(<syslog.h>)
#define OPENHEADERS_HAS_SYSLOG_H 1
#else
#define OPENHEADERS_HAS_SYSLOG_H 0
#endif
#if __has_include(<sys/ipc.h>)
#define OPENHEADERS_HAS_SYS_IPC_H 1
#else
#define OPENHEADERS_HAS_SYS_IPC_H 0
#endif
#if __has_include(<sys/mman.h>)
#define OPENHEADERS_HAS_SYS_MMAN_H 1
#else
#define OPENHEADERS_HAS_SYS_MMAN_H 0
#endif
#if __has_include(<sys/msg.h>)
#define OPENHEADERS_HAS_SYS_MSG_H 1
#else
#define OPENHEADERS_HAS_SYS_MSG_H 0
#endif
#if __has_include(<sys/resource.h>)
#define OPENHEADERS_HAS_SYS_RESOURCE_H 1
#else
#define OPENHEADERS_HAS_SYS_RESOURCE_H 0
#endif
#if __has_include(<sys/select.h>)
#define OPENHEADERS_HAS_SYS_SELECT_H 1
#else
#define OPENHEADERS_HAS_SYS_SELECT_H 0
#endif
#if __has_include(<sys/sem.h>)
#define OPENHEADERS_HAS_SYS_SEM_H 1
#else
#define OPENHEADERS_HAS_SYS_SEM_H 0
#endif
#if __has_include(<sys/shm.h>)
#define OPENHEADERS_HAS_SYS_SHM_H 1
#else
#define OPENHEADERS_HAS_SYS_SHM_H 0
#endif
#if __has_include(<sys/socket.h>)
#define OPENHEADERS_HAS_SYS_SOCKET_H 1
#else
#define OPENHEADERS_HAS_SYS_SOCKET_H 0
#endif
#if __has_include(<sys/statvfs.h>)
#define OPENHEADERS_HAS_SYS_STATVFS_H 1
#else
#define OPENHEADERS_HAS_SYS_STATVFS_H 0
#endif
#if __has_include(<sys/stat.h>)
#define OPENHEADERS_HAS_SYS_STAT_H 1
#else
#define OPENHEADERS_HAS_SYS_STAT_H 0
#endif
#if __has_include(<sys/times.h>)
#define OPENHEADERS_HAS_SYS_TIMES_H 1
#else
#define OPENHEADERS_HAS_SYS_TIMES_H 0
#endif
#if __has_include(<sys/time.h>)
#define OPENHEADERS_HAS_SYS_TIME_H 1
#else
#define OPENHEADERS_HAS_SYS_TIME_H 0
#endif
#if __has_include(<sys/types.h>)
#define OPENHEADERS_HAS_SYS_TYPES_H 1
#else
#define OPENHEADERS_HAS_SYS_TYPES_H 0
#endif
#if __has_include(<sys/uio.h>)
#define OPENHEADERS_HAS_SYS_UIO_H 1
#else
#define OPENHEADERS_HAS_SYS_UIO_H 0
#endif
#if __has_include(<sys/un.h>)
#define OPENHEADERS_HAS_SYS_UN_H 1
#else
#define OPENHEADERS_HAS_SYS_UN_H 0
#endif
#if __has_include(<sys/utsname.h>)
#define OPENHEADERS_HAS_SYS_UTSNAME_H 1
#else
#define OPENHEADERS_HAS_SYS_UTSNAME_H 0
#endif
#if __has_include(<sys/wait.h>)
#define OPENHEADERS_HAS_SYS_WAIT_H 1
#else
#define OPENHEADERS_HAS_SYS_WAIT_H 0
#endif
#if __has_include(<tar.h>)
#define OPENHEADERS_HAS_TAR_H 1
#else
#define OPENHEADERS_HAS_TAR_H 0
#endif
#if __has_include(<task.h>)
#define OPENHEADERS_HAS_TASK_H 1
#else
#define OPENHEADERS_HAS_TASK_H 0
#endif
#if __has_include(<tensorflow/c/c_api.h>)
#define OPENHEADERS_HAS_TENSORFLOW_C_C_API_H 1
#else
#define OPENHEADERS_HAS_TENSORFLOW_C_C_API_H 0
#endif
#if __has_include(<termios.h>)
#define OPENHEADERS_HAS_TERMIOS_H 1
#else
#define OPENHEADERS_HAS_TERMIOS_H 0
#endif
#if __has_include(<tesseract/capi.h>)
#define OPENHEADERS_HAS_TESSERACT_CAPI_H 1
#else
#define OPENHEADERS_HAS_TESSERACT_CAPI_H 0
#endif
#if __has_include(<tgmath.h>)
#define OPENHEADERS_HAS_TGMATH_H 1
#else
#define OPENHEADERS_HAS_TGMATH_H 0
#endif
#if __has_include(<threads.h>)
#define OPENHEADERS_HAS_THREADS_H 1
#else
#define OPENHEADERS_HAS_THREADS_H 0
#endif
#if __has_include(<tiff.h>)
#define OPENHEADERS_HAS_TIFF_H 1
#else
#define OPENHEADERS_HAS_TIFF_H 0
#endif
#if __has_include(<time.h>)
#define OPENHEADERS_HAS_TIME_H 1
#else
#define OPENHEADERS_HAS_TIME_H 0
#endif
#if __has_include(<torch/torch.h>)
#define OPENHEADERS_HAS_TORCH_TORCH_H 1
#else
#define OPENHEADERS_HAS_TORCH_TORCH_H 0
#endif
#if __has_include(<trace.h>)
#define OPENHEADERS_HAS_TRACE_H 1
#else
#define OPENHEADERS_HAS_TRACE_H 0
#endif
#if __has_include(<tvm/runtime/c_runtime_api.h>)
#define OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H 1
#else
#define OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H 0
#endif
#if __has_include(<uchar.h>)
#define OPENHEADERS_HAS_UCHAR_H 1
#else
#define OPENHEADERS_HAS_UCHAR_H 0
#endif
#if __has_include(<ucos_ii.h>)
#define OPENHEADERS_HAS_UCOS_II_H 1
#else
#define OPENHEADERS_HAS_UCOS_II_H 0
#endif
#if __has_include(<ulimit.h>)
#define OPENHEADERS_HAS_ULIMIT_H 1
#else
#define OPENHEADERS_HAS_ULIMIT_H 0
#endif
#if __has_include(<ultra64.h>)
#define OPENHEADERS_HAS_ULTRA64_H 1
#else
#define OPENHEADERS_HAS_ULTRA64_H 0
#endif
#if __has_include(<unicode/utypes.h>)
#define OPENHEADERS_HAS_UNICODE_UTYPES_H 1
#else
#define OPENHEADERS_HAS_UNICODE_UTYPES_H 0
#endif
#if __has_include(<unistd.h>)
#define OPENHEADERS_HAS_UNISTD_H 1
#else
#define OPENHEADERS_HAS_UNISTD_H 0
#endif
#if __has_include(<utime.h>)
#define OPENHEADERS_HAS_UTIME_H 1
#else
#define OPENHEADERS_HAS_UTIME_H 0
#endif
#if __has_include(<utmpx.h>)
#define OPENHEADERS_HAS_UTMPX_H 1
#else
#define OPENHEADERS_HAS_UTMPX_H 0
#endif
#if __has_include(<uuid/uuid.h>)
#define OPENHEADERS_HAS_UUID_UUID_H 1
#else
#define OPENHEADERS_HAS_UUID_UUID_H 0
#endif
#if __has_include(<vips/vips.h>)
#define OPENHEADERS_HAS_VIPS_VIPS_H 1
#else
#define OPENHEADERS_HAS_VIPS_VIPS_H 0
#endif
#if __has_include(<vorbis/codec.h>)
#define OPENHEADERS_HAS_VORBIS_CODEC_H 1
#else
#define OPENHEADERS_HAS_VORBIS_CODEC_H 0
#endif
#if __has_include(<vtkVersion.h>)
#define OPENHEADERS_HAS_VTKVERSION_H 1
#else
#define OPENHEADERS_HAS_VTKVERSION_H 0
#endif
#if __has_include(<vulkan/vulkan.h>)
#define OPENHEADERS_HAS_VULKAN_VULKAN_H 1
#else
#define OPENHEADERS_HAS_VULKAN_VULKAN_H 0
#endif
#if __has_include(<vxWorks.h>)
#define OPENHEADERS_HAS_VXWORKS_H 1
#else
#define OPENHEADERS_HAS_VXWORKS_H 0
#endif
#if __has_include(<wchar.h>)
#define OPENHEADERS_HAS_WCHAR_H 1
#else
#define OPENHEADERS_HAS_WCHAR_H 0
#endif
#if __has_include(<wctype.h>)
#define OPENHEADERS_HAS_WCTYPE_H 1
#else
#define OPENHEADERS_HAS_WCTYPE_H 0
#endif
#if __has_include(<winbase.h>)
#define OPENHEADERS_HAS_WINBASE_H 1
#else
#define OPENHEADERS_HAS_WINBASE_H 0
#endif
#if __has_include(<windef.h>)
#define OPENHEADERS_HAS_WINDEF_H 1
#else
#define OPENHEADERS_HAS_WINDEF_H 0
#endif
#if __has_include(<windows.h>)
#define OPENHEADERS_HAS_WINDOWS_H 1
#else
#define OPENHEADERS_HAS_WINDOWS_H 0
#endif
#if __has_include(<wingdi.h>)
#define OPENHEADERS_HAS_WINGDI_H 1
#else
#define OPENHEADERS_HAS_WINGDI_H 0
#endif
#if __has_include(<winsock2.h>)
#define OPENHEADERS_HAS_WINSOCK2_H 1
#else
#define OPENHEADERS_HAS_WINSOCK2_H 0
#endif
#if __has_include(<winuser.h>)
#define OPENHEADERS_HAS_WINUSER_H 1
#else
#define OPENHEADERS_HAS_WINUSER_H 0
#endif
#if __has_include(<wordexp.h>)
#define OPENHEADERS_HAS_WORDEXP_H 1
#else
#define OPENHEADERS_HAS_WORDEXP_H 0
#endif
#if __has_include(<ws2tcpip.h>)
#define OPENHEADERS_HAS_WS2TCPIP_H 1
#else
#define OPENHEADERS_HAS_WS2TCPIP_H 0
#endif
#if __has_include(<X11/Xlib.h>)
#define OPENHEADERS_HAS_X11_XLIB_H 1
#else
#define OPENHEADERS_HAS_X11_XLIB_H 0
#endif
#if __has_include(<xen/xen.h>)
#define OPENHEADERS_HAS_XEN_XEN_H 1
#else
#define OPENHEADERS_HAS_XEN_XEN_H 0
#endif
#if __has_include(<xinput.h>)
#define OPENHEADERS_HAS_XINPUT_H 1
#else
#define OPENHEADERS_HAS_XINPUT_H 0
#endif
#if __has_include(<yaml.h>)
#define OPENHEADERS_HAS_YAML_H 1
#else
#define OPENHEADERS_HAS_YAML_H 0
#endif
#if __has_include(<z88dk.h>)
#define OPENHEADERS_HAS_Z88DK_H 1
#else
#define OPENHEADERS_HAS_Z88DK_H 0
#endif
#if __has_include(<zephyr/kernel.h>)
#define OPENHEADERS_HAS_ZEPHYR_KERNEL_H 1
#else
#define OPENHEADERS_HAS_ZEPHYR_KERNEL_H 0
#endif
#if __has_include(<zlib.h>)
#define OPENHEADERS_HAS_ZLIB_H 1
#else
#define OPENHEADERS_HAS_ZLIB_H 0
#endif
#if __has_include(<zmouse.h>)
#define OPENHEADERS_HAS_ZMOUSE_H 1
#else
#define OPENHEADERS_HAS_ZMOUSE_H 0
#endif
'''

FILES['Code/Include/OpenHeaders/OpenHeaders.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * What the build machine can compile against. The answers are fixed when this library is built.
 * To test for a header in your own code, include OpenHeaders/Detect.h instead.
 */
#pragma once

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum OpenHeadersKind
{
    OPENHEADERS_KIND_STD,    /* ISO C */
    OPENHEADERS_KIND_POSIX,  /* Unix system header */
    OPENHEADERS_KIND_WIN,    /* Windows SDK */
    OPENHEADERS_KIND_OPEN,   /* open source, permissive or weak copyleft */
    OPENHEADERS_KIND_GPL,    /* open source, strong copyleft: check before shipping */
    OPENHEADERS_KIND_VENDOR, /* closed or restricted SDK */
    OPENHEADERS_KIND_NONE    /* not a C library: see note */
} OpenHeadersKind;

typedef struct OpenHeadersEntry
{
    const char* requested; /* the name people look for */
    const char* header;    /* the name to #include, or "" when there is none */
    const char* license;
    const char* vcpkg; /* package names, or "" */
    const char* apt;
    const char* note;
    OpenHeadersKind kind;
    int available;
} OpenHeadersEntry;

size_t OpenHeaders_Count(void);
/* Returns NULL past the end. */
const OpenHeadersEntry* OpenHeaders_At(size_t index);
/* Finds an entry by requested or real name. Returns NULL when unknown. */
const OpenHeadersEntry* OpenHeaders_Find(const char* name);

#ifdef __cplusplus
}
#endif
'''

FILES['Code/Include/OpenHeaders/Posix.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every Unix system header the machine has. Empty on Windows. Defines many names: include it in .c or .cpp files only. */
#pragma once

#include <OpenHeaders/Detect.h>

#if !defined(_WIN32)

#if OPENHEADERS_HAS_AIO_H
#include <aio.h>
#endif
#if OPENHEADERS_HAS_ALLOCA_H
#include <alloca.h>
#endif
#if OPENHEADERS_HAS_ARGP_H
#include <argp.h>
#endif
#if OPENHEADERS_HAS_ARPA_INET_H
#include <arpa/inet.h>
#endif
#if OPENHEADERS_HAS_CPIO_H
#include <cpio.h>
#endif
#if OPENHEADERS_HAS_DIRENT_H
#include <dirent.h>
#endif
#if OPENHEADERS_HAS_DLFCN_H
#include <dlfcn.h>
#endif
#if OPENHEADERS_HAS_FCNTL_H
#include <fcntl.h>
#endif
#if OPENHEADERS_HAS_FMTMSG_H
#include <fmtmsg.h>
#endif
#if OPENHEADERS_HAS_FNMATCH_H
#include <fnmatch.h>
#endif
#if OPENHEADERS_HAS_FTW_H
#include <ftw.h>
#endif
#if OPENHEADERS_HAS_GETOPT_H
#include <getopt.h>
#endif
#if OPENHEADERS_HAS_GLOB_H
#include <glob.h>
#endif
#if OPENHEADERS_HAS_GRP_H
#include <grp.h>
#endif
#if OPENHEADERS_HAS_ICONV_H
#include <iconv.h>
#endif
#if OPENHEADERS_HAS_LANGINFO_H
#include <langinfo.h>
#endif
#if OPENHEADERS_HAS_LIBGEN_H
#include <libgen.h>
#endif
#if OPENHEADERS_HAS_MALLOC_H
#include <malloc.h>
#endif
#if OPENHEADERS_HAS_MEMORY_H
#include <memory.h>
#endif
#if OPENHEADERS_HAS_MONETARY_H
#include <monetary.h>
#endif
#if OPENHEADERS_HAS_MQUEUE_H
#include <mqueue.h>
#endif
#if OPENHEADERS_HAS_NET_IF_H
#include <net/if.h>
#endif
#if OPENHEADERS_HAS_NETDB_H
#include <netdb.h>
#endif
#if OPENHEADERS_HAS_NETINET_IN_H
#include <netinet/in.h>
#endif
#if OPENHEADERS_HAS_NETINET_TCP_H
#include <netinet/tcp.h>
#endif
#if OPENHEADERS_HAS_NL_TYPES_H
#include <nl_types.h>
#endif
#if OPENHEADERS_HAS_POLL_H
#include <poll.h>
#endif
#if OPENHEADERS_HAS_PTHREAD_H
#include <pthread.h>
#endif
#if OPENHEADERS_HAS_PWD_H
#include <pwd.h>
#endif
#if OPENHEADERS_HAS_REGEX_H
#include <regex.h>
#endif
#if OPENHEADERS_HAS_SCHED_H
#include <sched.h>
#endif
#if OPENHEADERS_HAS_SEARCH_H
#include <search.h>
#endif
#if OPENHEADERS_HAS_SEMAPHORE_H
#include <semaphore.h>
#endif
#if OPENHEADERS_HAS_SPAWN_H
#include <spawn.h>
#endif
#if OPENHEADERS_HAS_STRINGS_H
#include <strings.h>
#endif
#if OPENHEADERS_HAS_SYS_IPC_H
#include <sys/ipc.h>
#endif
#if OPENHEADERS_HAS_SYS_MMAN_H
#include <sys/mman.h>
#endif
#if OPENHEADERS_HAS_SYS_MSG_H
#include <sys/msg.h>
#endif
#if OPENHEADERS_HAS_SYS_RESOURCE_H
#include <sys/resource.h>
#endif
#if OPENHEADERS_HAS_SYS_SELECT_H
#include <sys/select.h>
#endif
#if OPENHEADERS_HAS_SYS_SEM_H
#include <sys/sem.h>
#endif
#if OPENHEADERS_HAS_SYS_SHM_H
#include <sys/shm.h>
#endif
#if OPENHEADERS_HAS_SYS_SOCKET_H
#include <sys/socket.h>
#endif
#if OPENHEADERS_HAS_SYS_STAT_H
#include <sys/stat.h>
#endif
#if OPENHEADERS_HAS_SYS_STATVFS_H
#include <sys/statvfs.h>
#endif
#if OPENHEADERS_HAS_SYS_TIME_H
#include <sys/time.h>
#endif
#if OPENHEADERS_HAS_SYS_TIMES_H
#include <sys/times.h>
#endif
#if OPENHEADERS_HAS_SYS_TYPES_H
#include <sys/types.h>
#endif
#if OPENHEADERS_HAS_SYS_UIO_H
#include <sys/uio.h>
#endif
#if OPENHEADERS_HAS_SYS_UN_H
#include <sys/un.h>
#endif
#if OPENHEADERS_HAS_SYS_UTSNAME_H
#include <sys/utsname.h>
#endif
#if OPENHEADERS_HAS_SYS_WAIT_H
#include <sys/wait.h>
#endif
#if OPENHEADERS_HAS_SYSLOG_H
#include <syslog.h>
#endif
#if OPENHEADERS_HAS_TAR_H
#include <tar.h>
#endif
#if OPENHEADERS_HAS_TERMIOS_H
#include <termios.h>
#endif
#if OPENHEADERS_HAS_ULIMIT_H
#include <ulimit.h>
#endif
#if OPENHEADERS_HAS_UNISTD_H
#include <unistd.h>
#endif
#if OPENHEADERS_HAS_UTIME_H
#include <utime.h>
#endif
#if OPENHEADERS_HAS_UTMPX_H
#include <utmpx.h>
#endif
#if OPENHEADERS_HAS_WORDEXP_H
#include <wordexp.h>
#endif
#if OPENHEADERS_HAS_NETINET_IP_H
#include <netinet/ip.h>
#endif
#endif
'''

FILES['Code/Include/OpenHeaders/StandardC.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every ISO C header the compiler has. In C++, use the <c...> headers instead of these three groups. */
#pragma once

#include <OpenHeaders/Detect.h>

#if OPENHEADERS_HAS_ASSERT_H
#include <assert.h>
#endif
#if OPENHEADERS_HAS_CTYPE_H
#include <ctype.h>
#endif
#if OPENHEADERS_HAS_ERRNO_H
#include <errno.h>
#endif
#if OPENHEADERS_HAS_FENV_H
#include <fenv.h>
#endif
#if OPENHEADERS_HAS_FLOAT_H
#include <float.h>
#endif
#if OPENHEADERS_HAS_INTTYPES_H
#include <inttypes.h>
#endif
#if OPENHEADERS_HAS_ISO646_H
#include <iso646.h>
#endif
#if OPENHEADERS_HAS_LIMITS_H
#include <limits.h>
#endif
#if OPENHEADERS_HAS_LOCALE_H
#include <locale.h>
#endif
#if OPENHEADERS_HAS_MATH_H
#include <math.h>
#endif
#if OPENHEADERS_HAS_SETJMP_H
#include <setjmp.h>
#endif
#if OPENHEADERS_HAS_SIGNAL_H
#include <signal.h>
#endif
#if OPENHEADERS_HAS_STDARG_H
#include <stdarg.h>
#endif
#if OPENHEADERS_HAS_STDBOOL_H
#include <stdbool.h>
#endif
#if OPENHEADERS_HAS_STDDEF_H
#include <stddef.h>
#endif
#if OPENHEADERS_HAS_STDINT_H
#include <stdint.h>
#endif
#if OPENHEADERS_HAS_STDIO_H
#include <stdio.h>
#endif
#if OPENHEADERS_HAS_STDLIB_H
#include <stdlib.h>
#endif
#if OPENHEADERS_HAS_STRING_H
#include <string.h>
#endif
#if OPENHEADERS_HAS_TIME_H
#include <time.h>
#endif
#if OPENHEADERS_HAS_UCHAR_H
#include <uchar.h>
#endif
#if OPENHEADERS_HAS_WCHAR_H
#include <wchar.h>
#endif
#if OPENHEADERS_HAS_WCTYPE_H
#include <wctype.h>
#endif

/* These define names or macros that clash with C++. */
#ifndef __cplusplus
#if OPENHEADERS_HAS_COMPLEX_H
#include <complex.h>
#endif
#if OPENHEADERS_HAS_TGMATH_H
#include <tgmath.h>
#endif
#if OPENHEADERS_HAS_STDATOMIC_H
#include <stdatomic.h>
#endif
#if OPENHEADERS_HAS_STDALIGN_H
#include <stdalign.h>
#endif
#if OPENHEADERS_HAS_THREADS_H
#include <threads.h>
#endif
#endif
'''

FILES['Code/Include/OpenHeaders/WindowsApi.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* The Windows headers in an order that compiles. Empty elsewhere. Include it in .c or .cpp files only. */
#pragma once

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
/* winsock2.h must come before windows.h, which pulls in windef.h, winbase.h, wingdi.h and winuser.h. */
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <commdlg.h>
#include <mmsystem.h>
#include <rpc.h>
#include <shellapi.h>
#include <shlobj.h>
#include <zmouse.h>
/* Graphics, input and audio */
#include <d3d11.h>
#include <d3d9.h>
#include <dxgi.h>
#include <audioclient.h>
#include <dsound.h>
#include <xinput.h>
#endif
'''

FILES['Code/Platform/Android/PAL_android.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['Code/Platform/Linux/PAL_linux.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED TRUE)
'''

FILES['Code/Platform/Mac/PAL_mac.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['Code/Platform/Windows/PAL_windows.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED TRUE)
'''

FILES['Code/Platform/iOS/PAL_ios.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['Code/Source/Clients/CSharpScriptComponent.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CSharpScriptComponent.h"

#include <AzCore/RTTI/BehaviorContext.h>
#include <AzCore/Serialization/EditContext.h>
#include <AzCore/Serialization/SerializeContext.h>

namespace OpenCryBridge
{
    AZ_COMPONENT_IMPL(CSharpScriptComponent, "CSharpScriptComponent", CSharpScriptComponentTypeId);

    void CSharpScriptComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<CSharpScriptComponent, AZ::Component>()
                ->Version(1)
                ->Field("Class", &CSharpScriptComponent::m_class)
                ->Field("Properties", &CSharpScriptComponent::m_properties);

            if (auto* edit = serialize->GetEditContext())
            {
                edit->Class<CSharpScriptComponent>("C# Script", "Runs a C# class on this entity.")
                    ->ClassElement(AZ::Edit::ClassElements::EditorData, "")
                    ->Attribute(AZ::Edit::Attributes::Category, "Scripting")
                    ->Attribute(AZ::Edit::Attributes::AppearsInAddComponentMenu, AZ_CRC_CE("Game"))
                    ->Attribute(AZ::Edit::Attributes::AutoExpand, true)
                    ->DataElement(AZ::Edit::UIHandlers::Default, &CSharpScriptComponent::m_class, "Class", "Name of the C# class, for example Door.")
                    ->DataElement(
                        AZ::Edit::UIHandlers::Default, &CSharpScriptComponent::m_properties, "Properties",
                        "Values for members marked [Property] or [Exposed]. Vectors are written as 1,2,3.");
            }
        }

        if (auto* behavior = azrtti_cast<AZ::BehaviorContext*>(context))
        {
            behavior->EBus<CSharpScriptRequestBus>("CSharpScriptRequestBus")
                ->Attribute(AZ::Script::Attributes::Category, "Scripting")
                ->Event("SetProperty", &CSharpScriptRequestBus::Events::SetProperty)
                ->Event("GetProperty", &CSharpScriptRequestBus::Events::GetProperty);
        }
    }

    void CSharpScriptComponent::GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided)
    {
        provided.push_back(AZ_CRC_CE("CSharpScriptService"));
    }

    void CSharpScriptComponent::GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required)
    {
        required.push_back(AZ_CRC_CE("TransformService"));
    }

    void CSharpScriptComponent::Activate()
    {
        if (auto* runtime = Interface::Get(); runtime && runtime->IsRunning() && !m_class.empty())
        {
            m_instance = runtime->CreateScript(GetEntityId(), m_class, m_properties);
        }
        CSharpScriptRequestBus::Handler::BusConnect(GetEntityId());
    }

    void CSharpScriptComponent::Deactivate()
    {
        CSharpScriptRequestBus::Handler::BusDisconnect();
        if (auto* runtime = Interface::Get(); runtime && m_instance)
        {
            runtime->DestroyScript(m_instance);
        }
        m_instance = 0;
    }

    bool CSharpScriptComponent::SetProperty(const AZStd::string& name, const AZStd::string& value)
    {
        auto* runtime = Interface::Get();
        return runtime && m_instance && runtime->SetScriptProperty(m_instance, name, value);
    }

    AZStd::string CSharpScriptComponent::GetProperty(const AZStd::string& name)
    {
        auto* runtime = Interface::Get();
        return runtime && m_instance ? runtime->GetScriptProperty(m_instance, name) : AZStd::string();
    }
} // namespace OpenCryBridge
'''

FILES['Code/Source/Clients/CSharpScriptComponent.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/OpenCryBridgeBus.h>

#include <AzCore/Component/Component.h>

namespace OpenCryBridge
{
    //! Attaches one C# class to an entity. Add several to run several scripts.
    class CSharpScriptComponent
        : public AZ::Component
        , private CSharpScriptRequestBus::Handler
    {
    public:
        AZ_COMPONENT_DECL(CSharpScriptComponent);

        static void Reflect(AZ::ReflectContext* context);
        static void GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided);
        static void GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required);

    private:
        void Activate() override;
        void Deactivate() override;

        bool SetProperty(const AZStd::string& name, const AZStd::string& value) override;
        AZStd::string GetProperty(const AZStd::string& name) override;

        AZStd::string m_class;
        PropertyMap m_properties;
        OcbInstance m_instance = 0;
    };
} // namespace OpenCryBridge
'''

FILES['Code/Source/Clients/Module.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CSharpScriptComponent.h"
#include "SystemComponent.h"

#include <AzCore/Memory/SystemAllocator.h>
#include <AzCore/Module/Module.h>

namespace OpenCryBridge
{
    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, ModuleTypeId, AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.insert(m_descriptors.end(), { SystemComponent::CreateDescriptor(), CSharpScriptComponent::CreateDescriptor() });
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<SystemComponent>() };
        }
    };
} // namespace OpenCryBridge

#if defined(O3DE_GEM_NAME)
AZ_DECLARE_MODULE_CLASS(AZ_JOIN(Gem_, O3DE_GEM_NAME), OpenCryBridge::Module)
#else
AZ_DECLARE_MODULE_CLASS(Gem_OpenCryBridge, OpenCryBridge::Module)
#endif
'''

FILES['Code/Source/Clients/SystemComponent.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "SystemComponent.h"

#include <AzCore/Component/ComponentApplicationBus.h>
#include <AzCore/Component/Entity.h>
#include <AzCore/Component/TransformBus.h>
#include <AzCore/IO/FileIO.h>
#include <AzCore/JSON/stringbuffer.h>
#include <AzCore/JSON/writer.h>
#include <AzCore/Math/Transform.h>
#include <AzCore/Serialization/SerializeContext.h>
#include <AzCore/Settings/SettingsRegistry.h>
#include <AzFramework/Input/Channels/InputChannel.h>
#include <AzFramework/Physics/Common/PhysicsSceneQueries.h>
#include <AzFramework/Physics/PhysicsScene.h>
#include <AzFramework/Physics/RigidBodyBus.h>

namespace OpenCryBridge
{
    namespace
    {
        constexpr const char* RuntimeDirectoryKey = "/O3DE/OpenCryBridge/RuntimeDirectory";
        constexpr const char* ScriptPathKey = "/O3DE/OpenCryBridge/ScriptPath";
        constexpr float FallbackStep = 1.0f / 60.0f;

        AZ::Vector3 ToAz(const OcbVec3& v)
        {
            return AZ::Vector3(v.x, v.y, v.z);
        }

        OcbVec3 FromAz(const AZ::Vector3& v)
        {
            return { v.GetX(), v.GetY(), v.GetZ() };
        }

        int32_t CopyOut(AZStd::string_view text, char* buffer, int32_t capacity)
        {
            if (buffer && capacity > 0)
            {
                const size_t count = AZStd::min(text.size(), static_cast<size_t>(capacity - 1));
                memcpy(buffer, text.data(), count);
                buffer[count] = '\\0';
            }
            return static_cast<int32_t>(text.size());
        }

        AZStd::string Setting(const char* key)
        {
            AZStd::string value;
            if (auto* registry = AZ::SettingsRegistry::Get())
            {
                registry->Get(value, key);
            }
            AZ::IO::FixedMaxPath resolved;
            auto* files = AZ::IO::FileIOBase::GetInstance();
            if (!value.empty() && files && files->ResolvePath(resolved, AZ::IO::PathView(value)))
            {
                return AZStd::string(resolved.c_str());
            }
            return value;
        }

        AZ::Entity* FindEntity(OcbEntity id)
        {
            AZ::Entity* entity = nullptr;
            AZ::ComponentApplicationBus::BroadcastResult(entity, &AZ::ComponentApplicationRequests::FindEntity, AZ::EntityId(id));
            return entity;
        }

        Physics::RigidBodyRequests* FindBody(OcbEntity id)
        {
            return Physics::RigidBodyRequestBus::FindFirstHandler(AZ::EntityId(id));
        }

        // EntityId's invalid value is not 0, so 0 is translated at the boundary.
        OcbEntity ToHandle(AZ::EntityId id)
        {
            return id.IsValid() ? static_cast<OcbEntity>(static_cast<AZ::u64>(id)) : 0;
        }

        int32_t GetTransforms(void*, const OcbEntity* entities, OcbTransform* out, int32_t count)
        {
            int32_t done = 0;
            for (int32_t i = 0; i < count; ++i)
            {
                if (auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(entities[i])))
                {
                    const AZ::Transform& world = handler->GetWorldTM();
                    const AZ::Quaternion rotation = world.GetRotation();
                    out[i] = { FromAz(world.GetTranslation()), rotation.GetX(), rotation.GetY(), rotation.GetZ(), rotation.GetW(),
                               world.GetUniformScale() };
                    ++done;
                }
            }
            return done;
        }

        int32_t SetTransforms(void*, const OcbEntity* entities, const OcbTransform* in, int32_t count)
        {
            int32_t done = 0;
            for (int32_t i = 0; i < count; ++i)
            {
                const OcbTransform& value = in[i];
                const AZ::Quaternion rotation(value.qx, value.qy, value.qz, value.qw);
                const AZ::Vector3 position = ToAz(value.position);
                auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(entities[i]));
                // A NaN from a script would spread through physics and rendering, so it stops here.
                if (handler && position.IsFinite() && rotation.IsFinite() && !rotation.IsZero() && AZ::IsFiniteFloat(value.scale))
                {
                    handler->SetWorldTM(AZ::Transform(position, rotation.GetNormalized(), AZ::GetMax(value.scale, AZ::MinTransformScale)));
                    ++done;
                }
            }
            return done;
        }

        int32_t Raycast(void*, OcbVec3 start, OcbVec3 direction, float distance, OcbEntity ignore, OcbRayHit* out)
        {
            auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
            const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
            if (scene == AzPhysics::InvalidSceneHandle)
            {
                return 0;
            }
            AzPhysics::RayCastRequest request;
            request.m_start = ToAz(start);
            request.m_direction = ToAz(direction);
            request.m_distance = distance;
            request.m_filterCallback = [ignored = AZ::EntityId(ignore)](const AzPhysics::SimulatedBody* body, const Physics::Shape*)
            {
                return body && body->GetEntityId() == ignored ? AzPhysics::SceneQuery::QueryHitType::None
                                                              : AzPhysics::SceneQuery::QueryHitType::Block;
            };
            const AzPhysics::SceneQueryHits result = scenes->QueryScene(scene, &request);
            if (result.m_hits.empty())
            {
                return 0;
            }
            const AzPhysics::SceneQueryHit& hit = result.m_hits.front();
            *out = { ToHandle(hit.m_entityId), FromAz(hit.m_position), FromAz(hit.m_normal), hit.m_distance };
            return 1;
        }

        template<typename Call>
        int32_t WithBody(OcbEntity entity, Call&& call)
        {
            Physics::RigidBodyRequests* body = FindBody(entity);
            if (body)
            {
                call(*body);
            }
            return body ? 1 : 0;
        }

        AZStd::string ToJson(const PropertyMap& properties)
        {
            rapidjson::StringBuffer buffer;
            rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);
            writer.StartObject();
            for (const auto& [name, value] : properties)
            {
                writer.Key(name.c_str(), static_cast<rapidjson::SizeType>(name.size()));
                writer.String(value.c_str(), static_cast<rapidjson::SizeType>(value.size()));
            }
            writer.EndObject();
            return AZStd::string(buffer.GetString(), buffer.GetSize());
        }

        //! Reads a string through the "returns full length, or -1" convention of the ABI.
        template<typename Read>
        AZStd::string ReadString(Read&& read)
        {
            const int32_t length = read(nullptr, 0);
            if (length <= 0)
            {
                return {};
            }
            AZStd::string text(length + 1, '\\0');
            const int32_t written = read(text.data(), length + 1);
            text.resize(AZ::GetClamp(written, 0, length));
            return text;
        }
    } // namespace

    AZ_COMPONENT_IMPL(SystemComponent, "OpenCryBridgeSystemComponent", SystemComponentTypeId);

    SystemComponent::SystemComponent()
        : InputChannelEventListener(false)
        , m_physicsStep(
              [this](AzPhysics::SceneHandle, float step)
              {
                  if (m_host.IsRunning())
                  {
                      m_host.Api().fixed_tick(step);
                  }
              },
              aznumeric_cast<int32_t>(AzPhysics::SceneEvents::PhysicsStartFinishSimulationPriority::Scripting))
    {
    }

    void SystemComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<SystemComponent, AZ::Component>()->Version(1);
        }
    }

    void SystemComponent::GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided)
    {
        provided.push_back(AZ_CRC_CE("OpenCryBridgeService"));
    }

    void SystemComponent::GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible)
    {
        incompatible.push_back(AZ_CRC_CE("OpenCryBridgeService"));
    }

    OcbHostApi SystemComponent::MakeHostApi()
    {
        OcbHostApi api{};
        api.version = OCB_ABI_VERSION;
        api.size = sizeof(api);
        api.context = this;
        api.log = [](void* self, int32_t level, const char* message)
        {
            static_cast<SystemComponent*>(self)->m_cry.Log(static_cast<OcbLogLevel>(level), message);
        };
        api.execute_command = [](void* self, const char* command) -> int32_t
        {
            return static_cast<SystemComponent*>(self)->m_cry.Execute(command) ? 1 : 0;
        };
        api.get_cvar = [](void* self, const char* name, char* buffer, int32_t capacity) -> int32_t
        {
            const auto value = static_cast<SystemComponent*>(self)->m_cry.GetVariable(name);
            return value ? CopyOut(*value, buffer, capacity) : -1;
        };
        api.entity_exists = [](void*, OcbEntity id) -> int32_t
        {
            return FindEntity(id) ? 1 : 0;
        };
        api.entity_name = [](void*, OcbEntity id, char* buffer, int32_t capacity) -> int32_t
        {
            const AZ::Entity* entity = FindEntity(id);
            return entity ? CopyOut(entity->GetName(), buffer, capacity) : -1;
        };
        api.entity_find = [](void*, const char* name) -> OcbEntity
        {
            // Lowest id wins, so the answer does not depend on hash order.
            AZ::EntityId found;
            AZ::ComponentApplicationBus::Broadcast(
                &AZ::ComponentApplicationRequests::EnumerateEntities,
                [&found, name](AZ::Entity* entity)
                {
                    if (entity->GetState() == AZ::Entity::State::Active && entity->GetName() == name &&
                        (!found.IsValid() || entity->GetId() < found))
                    {
                        found = entity->GetId();
                    }
                });
            return ToHandle(found);
        };
        api.entity_parent = [](void*, OcbEntity id) -> OcbEntity
        {
            auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(id));
            return handler ? ToHandle(handler->GetParentId()) : 0;
        };
        api.get_transforms = &GetTransforms;
        api.set_transforms = &SetTransforms;
        api.raycast = &Raycast;
        api.get_velocity = [](void*, OcbEntity id, OcbVec3* out) -> int32_t
        {
            return WithBody(id, [out](Physics::RigidBodyRequests& body) { *out = FromAz(body.GetLinearVelocity()); });
        };
        api.set_velocity = [](void*, OcbEntity id, OcbVec3 value) -> int32_t
        {
            return WithBody(id, [&value](Physics::RigidBodyRequests& body) { body.SetLinearVelocity(ToAz(value)); });
        };
        api.apply_impulse = [](void*, OcbEntity id, OcbVec3 value) -> int32_t
        {
            return WithBody(id, [&value](Physics::RigidBodyRequests& body) { body.ApplyLinearImpulse(ToAz(value)); });
        };
        api.get_input = [](void* self, const char* channel) -> float
        {
            const auto& input = static_cast<SystemComponent*>(self)->m_input;
            const auto found = input.find(channel);
            return found != input.end() ? found->second : 0.0f;
        };
        return api;
    }

    void SystemComponent::Activate()
    {
        m_cry.Connect();
        const AZStd::string runtime = Setting(RuntimeDirectoryKey);
        if (!m_host.Start(std::filesystem::u8path(runtime.c_str()), MakeHostApi()))
        {
            AZ_Warning("C#", false, "C# is off: %s", m_host.Error().c_str());
            return;
        }
        if (const AZStd::string scripts = Setting(ScriptPathKey); !scripts.empty())
        {
            LoadScripts(scripts);
        }
        InputChannelEventListener::Connect();
        AZ::TickBus::Handler::BusConnect();
    }

    void SystemComponent::Deactivate()
    {
        AZ::TickBus::Handler::BusDisconnect();
        InputChannelEventListener::Disconnect();
        m_physicsStep.Disconnect();
        m_input.clear();
        m_host.Stop();
        m_cry.Disconnect();
    }

    void SystemComponent::ConnectPhysics()
    {
        auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
        const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
        if (scene != AzPhysics::InvalidSceneHandle)
        {
            scenes->RegisterSceneSimulationStartHandler(scene, m_physicsStep);
            m_unsimulated = 0.0f;
        }
    }

    void SystemComponent::OnTick(float deltaTime, AZ::ScriptTimePoint)
    {
        // The default scene appears and disappears with levels and game mode.
        if (!m_physicsStep.IsConnected())
        {
            ConnectPhysics();
        }
        if (!m_physicsStep.IsConnected())
        {
            // Without a physics scene, scripts still get fixed updates. A long stall is not replayed.
            m_unsimulated = AZ::GetMin(m_unsimulated + deltaTime, 5 * FallbackStep);
            for (; m_unsimulated >= FallbackStep; m_unsimulated -= FallbackStep)
            {
                m_host.Api().fixed_tick(FallbackStep);
            }
        }
        m_time += deltaTime;
        m_host.Api().tick(m_time, deltaTime);
    }

    int SystemComponent::GetTickOrder()
    {
        return AZ::TICK_GAME;
    }

    bool SystemComponent::OnInputChannelEventFiltered(const AzFramework::InputChannel& channel)
    {
        m_input[channel.GetInputChannelId().GetName()] = channel.IsStateEnded() ? 0.0f : channel.GetValue();
        return false; // scripts observe input and never take it from others
    }

    bool SystemComponent::IsRunning() const
    {
        return m_host.IsRunning();
    }

    bool SystemComponent::LoadScripts(const AZStd::string& path)
    {
        return m_host.IsRunning() && m_host.Api().load_scripts(path.c_str()) != 0;
    }

    OcbInstance SystemComponent::CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties)
    {
        return m_host.IsRunning() ? m_host.Api().create(ToHandle(entity), type.c_str(), ToJson(properties).c_str()) : 0;
    }

    void SystemComponent::DestroyScript(OcbInstance instance)
    {
        if (m_host.IsRunning())
        {
            m_host.Api().destroy(instance);
        }
    }

    bool SystemComponent::SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value)
    {
        return m_host.IsRunning() && m_host.Api().set_property(instance, name.c_str(), value.c_str()) != 0;
    }

    AZStd::string SystemComponent::GetScriptProperty(OcbInstance instance, const AZStd::string& name) const
    {
        if (!m_host.IsRunning())
        {
            return {};
        }
        return ReadString([&](char* buffer, int32_t capacity) { return m_host.Api().get_property(instance, name.c_str(), buffer, capacity); });
    }

    AZStd::string SystemComponent::DescribeScripts() const
    {
        if (!m_host.IsRunning())
        {
            return {};
        }
        return ReadString([&](char* buffer, int32_t capacity) { return m_host.Api().describe_types(buffer, capacity); });
    }
} // namespace OpenCryBridge
'''

FILES['Code/Source/Clients/SystemComponent.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include "../Cry/CryServices.h"
#include "../Host/DotNetHost.h"

#include <OpenCryBridge/OpenCryBridgeBus.h>

#include <AzCore/Component/Component.h>
#include <AzCore/Component/TickBus.h>
#include <AzCore/std/containers/unordered_map.h>
#include <AzFramework/Input/Events/InputChannelEventListener.h>
#include <AzFramework/Physics/Common/PhysicsEvents.h>

namespace OpenCryBridge
{
    //! Runs .NET and answers its calls. O3DE stays in charge of entities, time and physics.
    class SystemComponent
        : public AZ::Component
        , public Interface::Registrar
        , private AZ::TickBus::Handler
        , private AzFramework::InputChannelEventListener
    {
    public:
        AZ_COMPONENT_DECL(SystemComponent);

        SystemComponent();

        static void Reflect(AZ::ReflectContext* context);
        static void GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided);
        static void GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible);

        bool IsRunning() const override;
        bool LoadScripts(const AZStd::string& path) override;
        OcbInstance CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties) override;
        void DestroyScript(OcbInstance instance) override;
        bool SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value) override;
        AZStd::string GetScriptProperty(OcbInstance instance, const AZStd::string& name) const override;
        AZStd::string DescribeScripts() const override;

    private:
        void Activate() override;
        void Deactivate() override;
        void OnTick(float deltaTime, AZ::ScriptTimePoint time) override;
        int GetTickOrder() override;
        bool OnInputChannelEventFiltered(const AzFramework::InputChannel& channel) override;

        void ConnectPhysics();
        OcbHostApi MakeHostApi();

        DotNetHost m_host;
        CryServices m_cry;
        AZStd::unordered_map<AZStd::string, float> m_input;
        AzPhysics::SceneEvents::OnSceneSimulationStartHandler m_physicsStep;
        double m_time = 0.0;
        float m_unsimulated = 0.0f;
    };
} // namespace OpenCryBridge
'''

FILES['Code/Source/Cry/CryServices.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CryServices.h"

#include <AzCore/Console/IConsole.h>
#include <AzCore/Debug/Trace.h>
#include <AzCore/Interface/Interface.h>

#include <IConsole.h>
#include <ILog.h>
#include <ISystem.h>

namespace OpenCryBridge
{
    void CryServices::Connect()
    {
        // CrySystem may already be up, for example when the Gem is activated late.
        CrySystemRequestBus::BroadcastResult(m_system, &CrySystemRequestBus::Events::GetCrySystem);
        CrySystemEventBus::Handler::BusConnect();
    }

    void CryServices::Disconnect()
    {
        CrySystemEventBus::Handler::BusDisconnect();
        m_system = nullptr;
    }

    void CryServices::OnCrySystemInitialized(ISystem& system, const SSystemInitParams&)
    {
        m_system = &system;
    }

    void CryServices::OnCrySystemShutdown(ISystem&)
    {
        m_system = nullptr;
    }

    void CryServices::Log(OcbLogLevel level, const char* message) const
    {
        if (ILog* log = m_system ? m_system->GetILog() : nullptr)
        {
            const auto type = level == OCB_LOG_ERROR ? IMiniLog::eError : level == OCB_LOG_WARNING ? IMiniLog::eWarning : IMiniLog::eAlways;
            log->LogWithType(type, "[C#] %s", message);
            return;
        }
        AZ_Error("C#", level != OCB_LOG_ERROR, "%s", message);
        AZ_Warning("C#", level != OCB_LOG_WARNING, "%s", message);
        if (level == OCB_LOG_INFO)
        {
            AZ_Printf("C#", "%s\\n", message);
        }
    }

    bool CryServices::Execute(const char* command) const
    {
        // Commands registered with AzCore come first: they report whether they ran.
        if (auto* console = AZ::Interface<AZ::IConsole>::Get(); console && console->PerformCommand(command).IsSuccess())
        {
            return true;
        }
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            console->ExecuteString(command);
            return true;
        }
        return false;
    }

    AZStd::optional<AZStd::string> CryServices::GetVariable(const char* name) const
    {
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            if (ICVar* variable = console->GetCVar(name))
            {
                return AZStd::string(variable->GetString());
            }
        }
        if (auto* console = AZ::Interface<AZ::IConsole>::Get())
        {
            AZ::CVarFixedString value;
            if (console->GetCvarValue(name, value) == AZ::GetValueResult::Success)
            {
                return AZStd::string(value.c_str(), value.size());
            }
        }
        return AZStd::nullopt;
    }
} // namespace OpenCryBridge
'''

FILES['Code/Source/Cry/CryServices.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <AzCore/std/optional.h>
#include <AzCore/std/string/string.h>
#include <CrySystemBus.h>

namespace OpenCryBridge
{
    //! Logging, console commands and console variables through CryCommon, the CryEngine-derived
    //! layer that ships in O3DE. Falls back to AzCore when CrySystem is not running, as in tools
    //! and headless builds that leave it out.
    class CryServices : private CrySystemEventBus::Handler
    {
    public:
        void Connect();
        void Disconnect();

        void Log(OcbLogLevel level, const char* message) const;
        bool Execute(const char* command) const;
        AZStd::optional<AZStd::string> GetVariable(const char* name) const;

    private:
        void OnCrySystemInitialized(ISystem& system, const SSystemInitParams& parameters) override;
        void OnCrySystemShutdown(ISystem& system) override;

        ISystem* m_system = nullptr;
    };
} // namespace OpenCryBridge
'''

FILES['Code/Source/Host/DotNetHost.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "DotNetHost.h"

#include <array>
#include <cstdio>
#include <cstdlib>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#define OCB_CALL __cdecl
#define OCB_TEXT(text) L##text
#else
#include <dlfcn.h>
#define OCB_CALL
#define OCB_TEXT(text) text
#endif

namespace OpenCryBridge
{
    namespace
    {
        namespace fs = std::filesystem;
        using Char = fs::path::value_type; // UTF-16 on Windows and UTF-8 elsewhere, as hostfxr expects

        // The documented hostfxr entry points: https://learn.microsoft.com/dotnet/core/tutorials/netcore-hosting
        using InitializeFn = int32_t(OCB_CALL*)(const Char* runtimeConfig, const void* parameters, void** context);
        using GetDelegateFn = int32_t(OCB_CALL*)(void* context, int32_t type, void** function);
        using CloseFn = int32_t(OCB_CALL*)(void* context);
#if defined(_WIN32)
        using LoadAssemblyFn = int(__stdcall*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#else
        using LoadAssemblyFn = int (*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#endif
        constexpr int32_t LoadAssemblyAndGetFunctionPointer = 5;
        const Char* const UnmanagedCallersOnlyMethod = reinterpret_cast<const Char*>(static_cast<intptr_t>(-1));

        void* OpenLibrary(const fs::path& path)
        {
#if defined(_WIN32)
            return reinterpret_cast<void*>(::LoadLibraryW(path.c_str()));
#else
            return ::dlopen(path.c_str(), RTLD_LAZY | RTLD_LOCAL);
#endif
        }

        template<typename Function>
        Function Symbol(void* library, const char* name)
        {
#if defined(_WIN32)
            return reinterpret_cast<Function>(::GetProcAddress(static_cast<HMODULE>(library), name));
#else
            return reinterpret_cast<Function>(::dlsym(library, name));
#endif
        }

        fs::path Environment(const char* name)
        {
#if defined(_WIN32)
            const std::wstring wide(name, name + std::char_traits<char>::length(name));
            const wchar_t* value = ::_wgetenv(wide.c_str());
#else
            const char* value = std::getenv(name);
#endif
            return value ? fs::path(value) : fs::path();
        }

        //! Numeric parts of "10.0.16". A preview suffix is ignored, so a release sorts equal to its previews.
        std::array<int, 3> ParseVersion(const std::string& text)
        {
            std::array<int, 3> parts{};
            size_t index = 0;
            for (const char c : text)
            {
                if (c >= '0' && c <= '9')
                {
                    parts[index] = parts[index] * 10 + (c - '0');
                }
                else if (c != '.' || ++index == parts.size())
                {
                    break;
                }
            }
            return parts;
        }

        std::string Hex(int32_t code)
        {
            char buffer[16];
            std::snprintf(buffer, sizeof(buffer), "0x%08x", static_cast<unsigned>(code));
            return buffer;
        }

        LoadAssemblyFn g_loadAssembly = nullptr; // set once: the runtime lives as long as the process
    } // namespace

    fs::path DotNetHost::FindHostFxr(const fs::path& dotnetRoot)
    {
        std::vector<fs::path> roots;
        if (!dotnetRoot.empty())
        {
            roots.push_back(dotnetRoot);
        }
        else
        {
            roots.push_back(Environment("DOTNET_ROOT"));
#if defined(_WIN32)
            roots.push_back(Environment("ProgramFiles") / "dotnet");
#elif defined(__APPLE__)
            roots.insert(roots.end(), { "/usr/local/share/dotnet", "/opt/homebrew/opt/dotnet/libexec" });
#else
            roots.insert(roots.end(), { "/usr/lib/dotnet", "/usr/share/dotnet", "/usr/lib64/dotnet", "/snap/dotnet-sdk/current" });
#endif
#if !defined(_WIN32)
            if (const fs::path home = Environment("HOME"); !home.empty())
            {
                roots.push_back(home / ".dotnet");
            }
#endif
        }

#if defined(_WIN32)
        constexpr const char* fileName = "hostfxr.dll";
#elif defined(__APPLE__)
        constexpr const char* fileName = "libhostfxr.dylib";
#else
        constexpr const char* fileName = "libhostfxr.so";
#endif
        for (const fs::path& root : roots)
        {
            if (root.empty())
            {
                continue;
            }
            fs::path best;
            std::array<int, 3> bestVersion{ -1, 0, 0 };
            std::error_code error;
            for (const auto& entry : fs::directory_iterator(root / "host" / "fxr", error))
            {
                const auto version = ParseVersion(entry.path().filename().string());
                if (version > bestVersion && fs::exists(entry.path() / fileName, error))
                {
                    bestVersion = version;
                    best = entry.path() / fileName;
                }
            }
            if (!best.empty())
            {
                return best;
            }
        }
        return {};
    }

    bool DotNetHost::Start(const fs::path& runtimeDirectory, const OcbHostApi& host)
    {
        if (m_running)
        {
            return true;
        }
        const fs::path assembly = runtimeDirectory / "OpenCry.Managed.dll";
        const fs::path config = runtimeDirectory / "OpenCry.Managed.runtimeconfig.json";
        std::error_code error;
        if (!fs::exists(assembly, error) || !fs::exists(config, error))
        {
            return Fail("OpenCry.Managed was not found in " + runtimeDirectory.string() + ". Run Scripts/setup.py first.");
        }

        if (!g_loadAssembly)
        {
            const fs::path library = FindHostFxr();
            if (library.empty())
            {
                return Fail("No .NET runtime was found. Install .NET 10 or newer, or set DOTNET_ROOT.");
            }
            void* hostfxr = OpenLibrary(library);
            const auto initialize = hostfxr ? Symbol<InitializeFn>(hostfxr, "hostfxr_initialize_for_runtime_config") : nullptr;
            const auto getDelegate = hostfxr ? Symbol<GetDelegateFn>(hostfxr, "hostfxr_get_runtime_delegate") : nullptr;
            const auto close = hostfxr ? Symbol<CloseFn>(hostfxr, "hostfxr_close") : nullptr;
            if (!initialize || !getDelegate || !close)
            {
                return Fail("Could not load " + library.string());
            }

            void* context = nullptr;
            // Positive codes mean the runtime was already started by someone else, which is fine.
            int32_t code = initialize(config.c_str(), nullptr, &context);
            if (code < 0 || !context)
            {
                return Fail("The .NET runtime did not start (" + Hex(code) + "). The installed version may be too old.");
            }
            void* function = nullptr;
            code = getDelegate(context, LoadAssemblyAndGetFunctionPointer, &function);
            close(context);
            if (code != 0 || !function)
            {
                return Fail("The .NET runtime did not provide its loader (" + Hex(code) + ").");
            }
            g_loadAssembly = reinterpret_cast<LoadAssemblyFn>(function);
        }

        void* entry = nullptr;
        const int code = g_loadAssembly(assembly.c_str(), OCB_TEXT("OpenCry.Bridge, OpenCry.Managed"), OCB_TEXT("Initialize"),
            UnmanagedCallersOnlyMethod, nullptr, &entry);
        if (code != 0 || !entry)
        {
            return Fail("OpenCry.Bridge.Initialize could not be loaded (" + Hex(code) + ").");
        }

        m_api = {};
        m_api.version = OCB_ABI_VERSION;
        m_api.size = sizeof(OcbManagedApi);
        if (!reinterpret_cast<OcbInitializeFn>(entry)(&host, &m_api))
        {
            return Fail("The C# assemblies and this Gem were built from different versions. Rebuild both.");
        }
        m_error.clear();
        m_running = true;
        return true;
    }

    void DotNetHost::Stop()
    {
        if (m_running)
        {
            m_running = false;
            m_api.shutdown();
            m_api = {};
        }
    }

    bool DotNetHost::Fail(std::string message)
    {
        m_error = std::move(message);
        return false;
    }
} // namespace OpenCryBridge
'''

FILES['Code/Source/Host/DotNetHost.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <filesystem>
#include <string>

namespace OpenCryBridge
{
    //! Starts the .NET runtime inside this process and connects it to the bridge.
    //! Uses only the standard library, so it builds and is tested without O3DE.
    class DotNetHost
    {
    public:
        //! runtimeDirectory holds OpenCry.Managed.dll and its runtimeconfig.json.
        //! .NET cannot be unloaded or started twice in one process. Later calls reuse it.
        bool Start(const std::filesystem::path& runtimeDirectory, const OcbHostApi& host);
        void Stop();

        bool IsRunning() const { return m_running; }
        const OcbManagedApi& Api() const { return m_api; }
        const std::string& Error() const { return m_error; }

        //! Newest hostfxr library in the given .NET install, or in the usual places when empty.
        static std::filesystem::path FindHostFxr(const std::filesystem::path& dotnetRoot = {});

    private:
        bool Fail(std::string message);

        OcbManagedApi m_api{};
        std::string m_error;
        bool m_running = false;
    };
} // namespace OpenCryBridge
'''

FILES['Code/Source/OpenHeaders/Catalog.inl'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */

{ "assert.h", "assert.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ASSERT_H },
{ "complex.h", "complex.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_COMPLEX_H },
{ "ctype.h", "ctype.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_CTYPE_H },
{ "errno.h", "errno.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ERRNO_H },
{ "fenv.h", "fenv.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_FENV_H },
{ "float.h", "float.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_FLOAT_H },
{ "inttypes.h", "inttypes.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_INTTYPES_H },
{ "iso646.h", "iso646.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ISO646_H },
{ "limits.h", "limits.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_LIMITS_H },
{ "locale.h", "locale.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_LOCALE_H },
{ "math.h", "math.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_MATH_H },
{ "setjmp.h", "setjmp.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_SETJMP_H },
{ "signal.h", "signal.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_SIGNAL_H },
{ "stdalign.h", "stdalign.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDALIGN_H },
{ "stdarg.h", "stdarg.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDARG_H },
{ "stdatomic.h", "stdatomic.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDATOMIC_H },
{ "stdbool.h", "stdbool.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDBOOL_H },
{ "stddef.h", "stddef.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDDEF_H },
{ "stdint.h", "stdint.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDINT_H },
{ "stdio.h", "stdio.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDIO_H },
{ "stdlib.h", "stdlib.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDLIB_H },
{ "stdnoreturn.h", "stdnoreturn.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDNORETURN_H },
{ "string.h", "string.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STRING_H },
{ "tgmath.h", "tgmath.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_TGMATH_H },
{ "threads.h", "threads.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_THREADS_H },
{ "time.h", "time.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_TIME_H },
{ "uchar.h", "uchar.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_UCHAR_H },
{ "wchar.h", "wchar.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_WCHAR_H },
{ "wctype.h", "wctype.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_WCTYPE_H },
{ "aio.h", "aio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_AIO_H },
{ "alloca.h", "alloca.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ALLOCA_H },
{ "argp.h", "argp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ARGP_H },
{ "arpa/inet.h", "arpa/inet.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ARPA_INET_H },
{ "cpio.h", "cpio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_CPIO_H },
{ "dirent.h", "dirent.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_DIRENT_H },
{ "dlfcn.h", "dlfcn.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_DLFCN_H },
{ "fcntl.h", "fcntl.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FCNTL_H },
{ "fmtmsg.h", "fmtmsg.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FMTMSG_H },
{ "fnmatch.h", "fnmatch.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FNMATCH_H },
{ "ftw.h", "ftw.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FTW_H },
{ "getopt.h", "getopt.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GETOPT_H },
{ "glob.h", "glob.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GLOB_H },
{ "grp.h", "grp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GRP_H },
{ "iconv.h", "iconv.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ICONV_H },
{ "langinfo.h", "langinfo.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_LANGINFO_H },
{ "libgen.h", "libgen.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_LIBGEN_H },
{ "malloc.h", "malloc.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MALLOC_H },
{ "memory.h", "memory.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MEMORY_H },
{ "monetary.h", "monetary.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MONETARY_H },
{ "mqueue.h", "mqueue.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MQUEUE_H },
{ "ndbm.h", "ndbm.h", "GPL-3.0", "", "libgdbm-compat-dev", "provided on Linux by GDBM", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NDBM_H },
{ "net/if.h", "net/if.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NET_IF_H },
{ "netdb.h", "netdb.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETDB_H },
{ "netinet/in.h", "netinet/in.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_IN_H },
{ "netinet/tcp.h", "netinet/tcp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_TCP_H },
{ "nl_types.h", "nl_types.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NL_TYPES_H },
{ "poll.h", "poll.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_POLL_H },
{ "pthread.h", "pthread.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_PTHREAD_H },
{ "pwd.h", "pwd.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_PWD_H },
{ "regex.h", "regex.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_REGEX_H },
{ "sched.h", "sched.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SCHED_H },
{ "search.h", "search.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SEARCH_H },
{ "semaphore.h", "semaphore.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SEMAPHORE_H },
{ "spawn.h", "spawn.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SPAWN_H },
{ "strings.h", "strings.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_STRINGS_H },
{ "stropts.h", "stropts.h", "", "", "", "removed from glibc 2.30 and later", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_STROPTS_H },
{ "sys/ipc.h", "sys/ipc.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_IPC_H },
{ "sys/mman.h", "sys/mman.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_MMAN_H },
{ "sys/msg.h", "sys/msg.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_MSG_H },
{ "sys/resource.h", "sys/resource.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_RESOURCE_H },
{ "sys/select.h", "sys/select.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SELECT_H },
{ "sys/sem.h", "sys/sem.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SEM_H },
{ "sys/shm.h", "sys/shm.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SHM_H },
{ "sys/socket.h", "sys/socket.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SOCKET_H },
{ "sys/stat.h", "sys/stat.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_STAT_H },
{ "sys/statvfs.h", "sys/statvfs.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_STATVFS_H },
{ "sys/time.h", "sys/time.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TIME_H },
{ "sys/times.h", "sys/times.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TIMES_H },
{ "sys/types.h", "sys/types.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TYPES_H },
{ "sys/uio.h", "sys/uio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UIO_H },
{ "sys/un.h", "sys/un.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UN_H },
{ "sys/utsname.h", "sys/utsname.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UTSNAME_H },
{ "sys/wait.h", "sys/wait.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_WAIT_H },
{ "syslog.h", "syslog.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYSLOG_H },
{ "tar.h", "tar.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TAR_H },
{ "termios.h", "termios.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TERMIOS_H },
{ "trace.h", "trace.h", "", "", "", "POSIX tracing, not implemented by Linux", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TRACE_H },
{ "ulimit.h", "ulimit.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ULIMIT_H },
{ "unistd.h", "unistd.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UNISTD_H },
{ "utime.h", "utime.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UTIME_H },
{ "utmpx.h", "utmpx.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UTMPX_H },
{ "wordexp.h", "wordexp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_WORDEXP_H },
{ "tcp/ip.h", "netinet/ip.h", "", "", "", "IP header; TCP is netinet/tcp.h", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_IP_H },
{ "windows.h", "windows.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINDOWS_H },
{ "windef.h", "windef.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINDEF_H },
{ "winbase.h", "winbase.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINBASE_H },
{ "winuser.h", "winuser.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINUSER_H },
{ "wingdi.h", "wingdi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINGDI_H },
{ "winsock2.h", "winsock2.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINSOCK2_H },
{ "ws2tcpip.h", "ws2tcpip.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WS2TCPIP_H },
{ "shlobj.h", "shlobj.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_SHLOBJ_H },
{ "shellapi.h", "shellapi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_SHELLAPI_H },
{ "commdlg.h", "commdlg.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_COMMDLG_H },
{ "mmsystem.h", "mmsystem.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_MMSYSTEM_H },
{ "rpc.h", "rpc.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_RPC_H },
{ "zmouse.h", "zmouse.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_ZMOUSE_H },
{ "xinput.h", "xinput.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_XINPUT_H },
{ "dsound.h", "dsound.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DSOUND_H },
{ "audioclient.h", "audioclient.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_AUDIOCLIENT_H },
{ "d3d9.h", "d3d9.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_D3D9_H },
{ "d3d11.h", "d3d11.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_D3D11_H },
{ "dxgi.h", "dxgi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DXGI_H },
{ "dos.h", "dos.h", "", "", "", "DOS and old Windows compilers only", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DOS_H },
{ "yaml.h", "yaml.h", "MIT", "libyaml", "libyaml-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_YAML_H },
{ "expat.h", "expat.h", "MIT", "expat", "libexpat1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_EXPAT_H },
{ "libxml/xml.h", "libxml/parser.h", "MIT", "libxml2", "libxml2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBXML_PARSER_H },
{ "cbor.h", "cbor.h", "MIT", "libcbor", "libcbor-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CBOR_H },
{ "msgpack.h", "msgpack.h", "BSL-1.0", "msgpack-c", "libmsgpack-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MSGPACK_H },
{ "protobuf-c.h", "protobuf-c/protobuf-c.h", "BSD-2-Clause", "protobuf-c", "libprotobuf-c-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H },
{ "avro.h", "avro.h", "Apache-2.0", "avro-c", "libavro-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AVRO_H },
{ "bson.h", "bson/bson.h", "Apache-2.0", "libbson", "libbson-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BSON_BSON_H },
{ "json-c/json.h", "json-c/json.h", "MIT", "json-c", "libjson-c-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JSON_C_JSON_H },
{ "sqlite3.h", "sqlite3.h", "blessing", "sqlite3", "libsqlite3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SQLITE3_H },
{ "unicode/utypes.h", "unicode/utypes.h", "Unicode-3.0", "icu", "libicu-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UNICODE_UTYPES_H },
{ "pcre.h", "pcre2.h", "BSD-3-Clause", "pcre2", "libpcre2-dev", "PCRE2 replaces the retired PCRE", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PCRE2_H },
{ "uuid/uuid.h", "uuid/uuid.h", "BSD-3-Clause", "libuuid", "uuid-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UUID_UUID_H },
{ "harfbuzz/hb.h", "hb.h", "MIT", "harfbuzz", "libharfbuzz-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HB_H },
{ "freetype/ft2build.h", "ft2build.h", "FTL", "freetype", "libfreetype-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FT2BUILD_H },
{ "opus.h", "opus/opus.h", "BSD-3-Clause", "opus", "libopus-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPUS_OPUS_H },
{ "vorbis/codec.h", "vorbis/codec.h", "BSD-3-Clause", "libvorbis", "libvorbis-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VORBIS_CODEC_H },
{ "flac.h", "FLAC/all.h", "BSD-3-Clause", "libflac", "libflac-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FLAC_ALL_H },
{ "mpg123.h", "mpg123.h", "LGPL-2.1", "mpg123", "libmpg123-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MPG123_H },
{ "alsa/asoundlib.h", "alsa/asoundlib.h", "LGPL-2.1", "alsa", "libasound2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ALSA_ASOUNDLIB_H },
{ "pulse/simple.h", "pulse/simple.h", "LGPL-2.1", "", "libpulse-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PULSE_SIMPLE_H },
{ "al.h", "AL/al.h", "LGPL-2.0", "openal-soft", "libopenal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AL_AL_H },
{ "alc.h", "AL/alc.h", "LGPL-2.0", "openal-soft", "libopenal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AL_ALC_H },
{ "opensl/sl.h", "SLES/OpenSLES.h", "Khronos", "", "", "part of the Android NDK", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SLES_OPENSLES_H },
{ "sndfile.h", "sndfile.h", "LGPL-2.1", "libsndfile", "libsndfile1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SNDFILE_H },
{ "samplerate.h", "samplerate.h", "BSD-2-Clause", "libsamplerate", "libsamplerate0-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SAMPLERATE_H },
{ "soundtouch/SoundTouch.h", "soundtouch/SoundTouch.h", "LGPL-2.1", "soundtouch", "libsoundtouch-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H },
{ "ladspa.h", "ladspa.h", "LGPL-2.1", "", "ladspa-sdk", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LADSPA_H },
{ "lv2/lv2plug.in/ns/lv2core/lv2.h", "lv2/core/lv2.h", "ISC", "lv2", "lv2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LV2_CORE_LV2_H },
{ "jack/jack.h", "jack/jack.h", "LGPL-2.1", "jack2", "libjack-jackd2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JACK_JACK_H },
{ "portaudio.h", "portaudio.h", "MIT", "portaudio", "portaudio19-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PORTAUDIO_H },
{ "gsm.h", "gsm/gsm.h", "ISC", "libgsm", "libgsm1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GSM_GSM_H },
{ "speex/speex.h", "speex/speex.h", "BSD-3-Clause", "speex", "libspeex-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SPEEX_SPEEX_H },
{ "codec2.h", "codec2/codec2.h", "LGPL-2.1", "", "libcodec2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CODEC2_CODEC2_H },
{ "avcodec.h", "libavcodec/avcodec.h", "LGPL-2.1", "ffmpeg", "libavcodec-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H },
{ "avformat.h", "libavformat/avformat.h", "LGPL-2.1", "ffmpeg", "libavformat-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H },
{ "swscale.h", "libswscale/swscale.h", "LGPL-2.1", "ffmpeg", "libswscale-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H },
{ "stb_image.h", "stb_image.h", "MIT", "stb", "libstb-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_STB_IMAGE_H },
{ "stb_image_write.h", "stb_image_write.h", "MIT", "stb", "libstb-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_STB_IMAGE_WRITE_H },
{ "png.h", "png.h", "libpng-2.0", "libpng", "libpng-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PNG_H },
{ "jpeglib.h", "jpeglib.h", "IJG", "libjpeg-turbo", "libjpeg-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JPEGLIB_H },
{ "tiff.h", "tiff.h", "libtiff", "tiff", "libtiff-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TIFF_H },
{ "leptonica/allheaders.h", "leptonica/allheaders.h", "BSD-2-Clause", "leptonica", "libleptonica-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H },
{ "tesseract/capi.h", "tesseract/capi.h", "Apache-2.0", "tesseract", "libtesseract-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TESSERACT_CAPI_H },
{ "libraw/libraw.h", "libraw/libraw.h", "LGPL-2.1", "libraw", "libraw-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBRAW_LIBRAW_H },
{ "libvips/header.h", "vips/vips.h", "LGPL-2.1", "libvips", "libvips-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VIPS_VIPS_H },
{ "gd.h", "gd.h", "GD", "libgd", "libgd-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GD_H },
{ "cairo.h", "cairo/cairo.h", "LGPL-2.1", "cairo", "libcairo2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CAIRO_CAIRO_H },
{ "cairo-pdf.h", "cairo/cairo-pdf.h", "LGPL-2.1", "cairo", "libcairo2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H },
{ "ImageMagick/magick.h", "MagickWand/MagickWand.h", "ImageMagick", "imagemagick", "libmagickwand-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H },
{ "opencv2/core.h", "opencv2/core.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_CORE_HPP },
{ "opencv2/imgproc.h", "opencv2/imgproc.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP },
{ "opencv2/highgui.h", "opencv2/highgui.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP },
{ "podofo.h", "podofo/podofo.h", "LGPL-2.0", "podofo", "libpodofo-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PODOFO_PODOFO_H },
{ "cups/cups.h", "cups/cups.h", "Apache-2.0", "", "libcups2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CUPS_CUPS_H },
{ "GL/gl.h", "GL/gl.h", "MIT", "opengl", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GL_H },
{ "opengl/gl.h", "GL/gl.h", "MIT", "opengl", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GL_H },
{ "GL/glu.h", "GL/glu.h", "SGI-B-2.0", "glu", "libglu1-mesa-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GLU_H },
{ "GL/glext.h", "GL/glext.h", "MIT", "opengl-registry", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GLEXT_H },
{ "vulkan/vulkan.h", "vulkan/vulkan.h", "Apache-2.0", "vulkan-headers", "libvulkan-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VULKAN_VULKAN_H },
{ "opencl.h", "CL/cl.h", "Apache-2.0", "opencl", "opencl-headers", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CL_CL_H },
{ "opencl/cl.h", "CL/cl.h", "Apache-2.0", "opencl", "opencl-headers", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CL_CL_H },
{ "X11/Xlib.h", "X11/Xlib.h", "MIT", "libx11", "libx11-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_X11_XLIB_H },
{ "glib.h", "glib.h", "LGPL-2.1", "glib", "libglib2.0-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GLIB_H },
{ "gtk/gtk.h", "gtk/gtk.h", "LGPL-2.1", "gtk", "libgtk-4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GTK_GTK_H },
{ "SDL2/SDL.h", "SDL2/SDL.h", "Zlib", "sdl2", "libsdl2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SDL2_SDL_H },
{ "GLFW/glfw3.h", "GLFW/glfw3.h", "Zlib", "glfw3", "libglfw3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GLFW_GLFW3_H },
{ "imgui.h", "imgui.h", "MIT", "imgui", "libimgui-dev", "O3DE has an ImGui Gem", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_H },
{ "imgui_impl_win32.h", "imgui_impl_win32.h", "MIT", "imgui", "libimgui-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H },
{ "imgui_impl_opengl3.h", "imgui_impl_opengl3.h", "MIT", "imgui", "libimgui-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H },
{ "nuklear.h", "nuklear.h", "MIT", "nuklear", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_NUKLEAR_H },
{ "box2d/box2d.h", "box2d/box2d.h", "MIT", "box2d", "libbox2d-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BOX2D_BOX2D_H },
{ "bullet/btBulletCollisionCommon.h", "btBulletCollisionCommon.h", "Zlib", "bullet3", "libbullet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H },
{ "bullet/btBulletDynamicsCommon.h", "btBulletDynamicsCommon.h", "Zlib", "bullet3", "libbullet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H },
{ "ode/ode.h", "ode/ode.h", "BSD-3-Clause", "ode", "libode-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ODE_ODE_H },
{ "chipmunk/chipmunk.h", "chipmunk/chipmunk.h", "MIT", "chipmunk", "chipmunk-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H },
{ "mujoco/mjdata.h", "mujoco/mjdata.h", "Apache-2.0", "mujoco", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MUJOCO_MJDATA_H },
{ "gazebo/gazebo.h", "gz/sim/Server.hh", "Apache-2.0", "", "", "Gazebo Classic is retired; O3DE has ROS 2 Gems", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GZ_SIM_SERVER_HH },
{ "ros/ros.h", "rclcpp/rclcpp.hpp", "Apache-2.0", "", "", "ROS 2 replaces ROS 1; O3DE has a ROS 2 Gem", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP },
{ "ompl/base/StateSpace.h", "ompl/base/StateSpace.h", "BSD-3-Clause", "ompl", "libompl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H },
{ "assimp/Importer.h", "assimp/Importer.hpp", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP },
{ "assimp/scene.h", "assimp/scene.h", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_SCENE_H },
{ "assimp/assimp.h", "assimp/cimport.h", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_CIMPORT_H },
{ "lib3mf.h", "lib3mf.h", "BSD-2-Clause", "lib3mf", "lib3mf-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIB3MF_H },
{ "physfs.h", "physfs.h", "Zlib", "physfs", "libphysfs-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PHYSFS_H },
{ "physicsfs.h", "physfs.h", "Zlib", "physfs", "libphysfs-dev", "same library as physfs.h", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PHYSFS_H },
{ "lua.h", "lua.h", "MIT", "lua", "liblua5.4-dev", "O3DE already embeds Lua", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LUA_H },
{ "lualib.h", "lualib.h", "MIT", "lua", "liblua5.4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LUALIB_H },
{ "lauxlib.h", "lauxlib.h", "MIT", "lua", "liblua5.4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LAUXLIB_H },
{ "python.h", "Python.h", "PSF-2.0", "python3", "python3-dev", "O3DE already embeds Python", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PYTHON_H },
{ "mono/metadata/assembly.h", "mono/metadata/assembly.h", "MIT", "", "libmono-2.0-dev", "this Gem hosts modern .NET instead", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H },
{ "zlib.h", "zlib.h", "Zlib", "zlib", "zlib1g-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ZLIB_H },
{ "miniz.h", "miniz.h", "MIT", "miniz", "libminiz-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MINIZ_H },
{ "archive.h", "archive.h", "BSD-2-Clause", "libarchive", "libarchive-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ARCHIVE_H },
{ "curl/curl.h", "curl/curl.h", "curl", "curl", "libcurl4-openssl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CURL_CURL_H },
{ "openssl/ssl.h", "openssl/ssl.h", "Apache-2.0", "openssl", "libssl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENSSL_SSL_H },
{ "net/enet.h", "enet/enet.h", "MIT", "enet", "libenet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ENET_ENET_H },
{ "secp256k1.h", "secp256k1.h", "MIT", "secp256k1", "libsecp256k1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SECP256K1_H },
{ "ed25519.h", "sodium.h", "ISC", "libsodium", "libsodium-dev", "libsodium provides Ed25519", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SODIUM_H },
{ "sofia-sip/sip.h", "sofia-sip/sip.h", "LGPL-2.1", "", "libsofia-sip-ua-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOFIA_SIP_SIP_H },
{ "bitcoin/block.h", "bitcoin/block.h", "MIT", "", "", "Bitcoin Core source tree, not an installed library", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BITCOIN_BLOCK_H },
{ "gdal.h", "gdal.h", "MIT", "gdal", "libgdal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GDAL_H },
{ "ogr_api.h", "ogr_api.h", "MIT", "gdal", "libgdal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OGR_API_H },
{ "proj_api.h", "proj.h", "MIT", "proj", "libproj-dev", "proj_api.h was removed in PROJ 8", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PROJ_H },
{ "geos_c.h", "geos_c.h", "LGPL-2.1", "geos", "libgeos-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GEOS_C_H },
{ "liblas/capi/liblas.h", "liblas/capi/liblas.h", "BSD-3-Clause", "liblas", "liblas-c-dev", "PDAL is the maintained successor", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H },
{ "shapefil.h", "shapefil.h", "MIT", "shapelib", "libshp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SHAPEFIL_H },
{ "mapserver.h", "mapserver/mapserver.h", "MIT", "", "libmapserver-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H },
{ "sosi.h", "sosi.h", "MIT", "", "", "FYBA", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOSI_H },
{ "dcmtk/dcmdata/dctk.h", "dcmtk/dcmdata/dctk.h", "BSD-3-Clause", "dcmtk", "libdcmtk-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H },
{ "itkImage.h", "itkImage.h", "Apache-2.0", "itk", "libinsighttoolkit5-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ITKIMAGE_H },
{ "vtk.h", "vtkVersion.h", "BSD-3-Clause", "vtk", "libvtk9-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VTKVERSION_H },
{ "openslide.h", "openslide/openslide.h", "LGPL-2.1", "openslide", "libopenslide-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H },
{ "htslib/sam.h", "htslib/sam.h", "MIT", "htslib", "libhts-dev", "also reads BAM", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_SAM_H },
{ "bam.h", "htslib/sam.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_SAM_H },
{ "vcf.h", "htslib/vcf.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_VCF_H },
{ "fasta.h", "htslib/faidx.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_FAIDX_H },
{ "gromacs/trajectory.h", "gromacs/trajectory/trajectoryframe.h", "LGPL-2.1", "", "libgromacs-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H },
{ "SoapySDR/Device.h", "SoapySDR/Device.h", "BSL-1.0", "", "libsoapysdr-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOAPYSDR_DEVICE_H },
{ "tensorflow/c/c_api.h", "tensorflow/c/c_api.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TENSORFLOW_C_C_API_H },
{ "onnxruntime_c_api.h", "onnxruntime_c_api.h", "MIT", "onnxruntime", "libonnxruntime-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ONNXRUNTIME_C_API_H },
{ "tvm/runtime/c_runtime_api.h", "tvm/runtime/c_runtime_api.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H },
{ "libtorch/torch.h", "torch/torch.h", "BSD-3-Clause", "libtorch", "libtorch-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TORCH_TORCH_H },
{ "mxnet/c_api.h", "mxnet/c_api.h", "Apache-2.0", "", "", "the project is retired", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MXNET_C_API_H },
{ "QuEST.h", "quest.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_QUEST_H },
{ "freertos/FreeRTOS.h", "FreeRTOS.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FREERTOS_H },
{ "freertos/task.h", "task.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TASK_H },
{ "freertos/queue.h", "queue.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_QUEUE_H },
{ "freertos/semphr.h", "semphr.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SEMPHR_H },
{ "rtems.h", "rtems.h", "BSD-2-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RTEMS_H },
{ "zephyr/kernel.h", "zephyr/kernel.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ZEPHYR_KERNEL_H },
{ "contiki.h", "contiki.h", "BSD-3-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CONTIKI_H },
{ "ucos_ii.h", "ucos_ii.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UCOS_II_H },
{ "xenomai/rtdm.h", "rtdm/rtdm.h", "LGPL-2.1", "", "libxenomai-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RTDM_RTDM_H },
{ "dnp3.h", "opendnp3/DNP3Manager.h", "Apache-2.0", "", "", "archived upstream", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H },
{ "mbmaster.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "libmodbus covers the master role", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "mb_slave.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "libmodbus covers the slave role", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "modbus_solar.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "SunSpec registers over Modbus", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "opcua.h", "open62541/server.h", "MPL-2.0", "open62541", "libopen62541-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPEN62541_SERVER_H },
{ "csp/csp.h", "csp/csp.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CSP_CSP_H },
{ "libsgp4/sgp4.h", "SGP4.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SGP4_H },
{ "energyplus/api.h", "EnergyPlus/api/runtime.h", "BSD-3-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H },
{ "fuse.h", "fuse3/fuse.h", "LGPL-2.1", "libfuse", "libfuse3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FUSE3_FUSE_H },
{ "libvirt/libvirt.h", "libvirt/libvirt.h", "LGPL-2.1", "libvirt", "libvirt-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H },
{ "xen/xen.h", "xen/xen.h", "MIT", "", "libxen-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_XEN_XEN_H },
{ "libsolv/solver.h", "solv/solver.h", "BSD-3-Clause", "", "libsolv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOLV_SOLVER_H },
{ "ostree.h", "ostree-1/ostree.h", "LGPL-2.0", "", "libostree-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OSTREE_1_OSTREE_H },
{ "snapd-glib.h", "snapd-glib/snapd-glib.h", "LGPL-2.0", "", "libsnapd-glib-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H },
{ "flatpak.h", "flatpak/flatpak.h", "LGPL-2.1", "", "libflatpak-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FLATPAK_FLATPAK_H },
{ "libpaper.h", "paper.h", "LGPL-2.1", "", "libpaper-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PAPER_H },
{ "ogc/gx.h", "ogc/gx.h", "Zlib", "", "", "devkitPro libogc: GameCube and Wii", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OGC_GX_H },
{ "nds.h", "nds.h", "Zlib", "", "", "devkitPro libnds: Nintendo DS", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_NDS_H },
{ "3ds.h", "3ds.h", "Zlib", "", "", "devkitPro libctru: Nintendo 3DS", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_3DS_H },
{ "switch.h", "switch.h", "ISC", "", "", "devkitPro libnx: Nintendo Switch homebrew", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SWITCH_H },
{ "libdragon.h", "libdragon.h", "Unlicense", "", "", "Nintendo 64", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBDRAGON_H },
{ "ps2sdk.h", "kernel.h", "AFL-2.0", "", "", "ps2dev: PlayStation 2", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_KERNEL_H },
{ "z88dk.h", "z88dk.h", "Clarified Artistic", "", "", "Z80 machines", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_Z88DK_H },
{ "nova/nova.h", "libnova/libnova.h", "LGPL-2.0", "", "libnova-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H },
{ "freeswitch.h", "switch.h", "MPL-1.1", "", "", "MPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SWITCH_H },
{ "zfs.h", "libzfs.h", "CDDL-1.0", "", "libzfslinux-dev", "CDDL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBZFS_H },
{ "immintrin.h", "immintrin.h", "", "", "", "compiler intrinsics, x86 only", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMMINTRIN_H },
{ "ao/ao.h", "ao/ao.h", "GPL-2.0", "", "libao-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_AO_AO_H },
{ "rubberband/RubberBandStretcher.h", "rubberband/RubberBandStretcher.h", "GPL-2.0", "rubberband", "librubberband-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H },
{ "gnuradio/fft/fft.h", "gnuradio/fft/fft.h", "GPL-3.0", "", "gnuradio-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_GNURADIO_FFT_FFT_H },
{ "gnss-sdr.h", "", "GPL-3.0", "", "gnss-sdr", "a program; it streams results over UDP", OPENHEADERS_KIND_GPL, 0 },
{ "gpredict.h", "", "GPL-2.0", "", "gpredict", "a program; it has a TCP control port", OPENHEADERS_KIND_GPL, 0 },
{ "pHash.h", "pHash.h", "GPL-3.0", "", "libphash0-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_PHASH_H },
{ "ch.h", "ch.h", "GPL-3.0", "", "", "ChibiOS/RT", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_CH_H },
{ "rtai.h", "rtai.h", "GPL-2.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RTAI_H },
{ "libiec61850.h", "iec61850_client.h", "GPL-3.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_IEC61850_CLIENT_H },
{ "lib60870.h", "cs104_connection.h", "GPL-3.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_CS104_CONNECTION_H },
{ "ethercat.h", "ethercat.h", "GPL-2.0", "", "", "SOEM", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ETHERCAT_H },
{ "profinet.h", "pnet_api.h", "GPL-3.0", "", "", "p-net", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_PNET_API_H },
{ "gbdk.h", "gb/gb.h", "GPL-2.0", "", "", "GBDK-2020, with a linking exception", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_GB_GB_H },
{ "qemu/qemu-common.h", "qemu-plugin.h", "GPL-2.0", "", "", "QEMU has no library; its plugin header is public", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_QEMU_PLUGIN_H },
{ "ntfs-3g/ntfs.h", "ntfs-3g/volume.h", "GPL-2.0", "", "ntfs-3g-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_NTFS_3G_VOLUME_H },
{ "ext2fs/ext2fs.h", "ext2fs/ext2fs.h", "GPL-2.0", "", "libext2fs-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_EXT2FS_EXT2FS_H },
{ "asterisk.h", "asterisk.h", "GPL-2.0", "", "asterisk-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ASTERISK_H },
{ "ortp/ortp.h", "ortp/ortp.h", "AGPL-3.0", "", "libortp-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ORTP_ORTP_H },
{ "poppler.h", "poppler/cpp/poppler-document.h", "GPL-2.0", "poppler", "libpoppler-cpp-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H },
{ "mupdf/fitz.h", "mupdf/fitz.h", "AGPL-3.0", "libmupdf", "libmupdf-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_MUPDF_FITZ_H },
{ "rpm/rpmlib.h", "rpm/rpmlib.h", "GPL-2.0", "", "librpm-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RPM_RPMLIB_H },
{ "dpkg/dpkg.h", "dpkg/dpkg.h", "GPL-2.0", "", "libdpkg-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_DPKG_DPKG_H },
{ "dcraw.h", "libraw/libraw.h", "GPL-2.0", "libraw", "libraw-dev", "dcraw is one C file; LibRaw is its library form", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_LIBRAW_LIBRAW_H },
{ "openscad.h", "", "GPL-2.0", "", "openscad", "a program: call it and import the STL or 3MF result", OPENHEADERS_KIND_GPL, 0 },
{ "FMOD/fmod.h", "fmod.h", "proprietary", "", "", "O3DE has a MiniAudio Gem as an open choice", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_FMOD_H },
{ "cuda_runtime.h", "cuda_runtime.h", "proprietary", "", "", "OpenCL and Vulkan compute are open", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_CUDA_RUNTIME_H },
{ "vxworks.h", "vxWorks.h", "proprietary", "", "", "", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_VXWORKS_H },
{ "vmware.h", "", "proprietary", "", "", "open-vm-tools covers the guest side", OPENHEADERS_KIND_VENDOR, 0 },
{ "psxsdk.h", "", "mixed", "", "", "use PSn00bSDK (MPL-2.0)", OPENHEADERS_KIND_VENDOR, 0 },
{ "libultra.h", "ultra64.h", "proprietary", "", "", "use libdragon", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_ULTRA64_H },
{ "hstl.h", "", "", "", "", "STL files: import through Assimp", OPENHEADERS_KIND_NONE, 0 },
{ "gcode.h", "", "", "", "", "a text format, one command per line", OPENHEADERS_KIND_NONE, 0 },
{ "sdlang.h", "", "", "", "", "a text format", OPENHEADERS_KIND_NONE, 0 },
{ "ilbc.h", "", "BSD-3-Clause", "", "", "part of the WebRTC source tree", OPENHEADERS_KIND_NONE, 0 },
{ "vbox.h", "", "GPL-3.0", "", "", "VirtualBox offers a web service and COM interface", OPENHEADERS_KIND_NONE, 0 },
{ "darknet.h", "", "public domain", "", "", "source tree only; ONNX Runtime is packaged", OPENHEADERS_KIND_NONE, 0 },
{ "satnogs.h", "", "AGPL-3.0", "", "", "REST API", OPENHEADERS_KIND_NONE, 0 },
{ "libgreenstar.h", "", "", "", "", "no public project found", OPENHEADERS_KIND_NONE, 0 },
{ "sunspec.h", "", "", "", "", "register maps read over Modbus", OPENHEADERS_KIND_NONE, 0 },
{ "openadr.h", "", "", "", "", "XML or JSON over HTTPS", OPENHEADERS_KIND_NONE, 0 },
{ "plc.h", "", "", "", "", "IEC 61131-3: use Modbus or OPC UA", OPENHEADERS_KIND_NONE, 0 },
{ "scada.h", "", "", "", "", "a kind of system: use OPC UA, Modbus or DNP3", OPENHEADERS_KIND_NONE, 0 },
{ "projectq.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "cirq.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "qiskit/qasm.h", "", "Apache-2.0", "", "", "OpenQASM is a text format", OPENHEADERS_KIND_NONE, 0 },
{ "qsharp.h", "", "MIT", "", "", "a language with a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "monero/crypto.h", "", "BSD-3-Clause", "", "", "JSON-RPC to a wallet daemon", OPENHEADERS_KIND_NONE, 0 },
{ "web3.h", "", "", "", "", "JSON-RPC to an Ethereum node", OPENHEADERS_KIND_NONE, 0 },
{ "solana.h", "", "Apache-2.0", "", "", "JSON-RPC to a node", OPENHEADERS_KIND_NONE, 0 },
{ "ripple/ledger.h", "", "ISC", "", "", "JSON-RPC or WebSocket to rippled", OPENHEADERS_KIND_NONE, 0 },
{ "hyperledger/fabric.h", "", "Apache-2.0", "", "", "gRPC gateway", OPENHEADERS_KIND_NONE, 0 },
{ "BlockEmulator.h", "", "", "", "", "a research program in Go", OPENHEADERS_KIND_NONE, 0 },
{ "GeoChain.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "NeuChain.h", "", "", "", "", "a research program", OPENHEADERS_KIND_NONE, 0 },
{ "OpenSimulator.h", "", "BSD-3-Clause", "", "", "C# server: use the libremetaverse NuGet package", OPENHEADERS_KIND_NONE, 0 },
{ "Aurora-Sim.h", "", "BSD-3-Clause", "", "", "C# OpenSimulator fork", OPENHEADERS_KIND_NONE, 0 },
{ "Halcyon.h", "", "BSD-3-Clause", "", "", "C# OpenSimulator fork", OPENHEADERS_KIND_NONE, 0 },
{ "libopenmetaverse.h", "", "BSD-3-Clause", "", "", "C#: reference it from a script project", OPENHEADERS_KIND_NONE, 0 },
{ "libremetaverse.h", "", "BSD-3-Clause", "", "", "C#: NuGet package LibreMetaverse", OPENHEADERS_KIND_NONE, 0 },
{ "VOS.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "PyOGP.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "Corrade.h", "", "", "", "", "HTTP and MQTT interface; the C++ library of this name is unrelated", OPENHEADERS_KIND_NONE, 0 },
{ "XMPP.h", "strophe.h", "MIT", "", "libstrophe-dev", "libstrophe is a C client for XMPP", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_STROPHE_H },
{ "Subway.h", "", "GPL-3.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Empathy.h", "", "GPL-2.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Instantbird.h", "", "MPL-2.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Matrioshka.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "irc.h", "libircclient.h", "LGPL-3.0", "", "libircclient-dev", "a line-based text protocol", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_LIBIRCCLIENT_H },
{ "bbs.h", "", "", "", "", "Telnet or SSH with ANSI text", OPENHEADERS_KIND_NONE, 0 },
{ "tor.h", "", "BSD-3-Clause", "", "tor", "SOCKS5 on 9050 and a control port on 9051", OPENHEADERS_KIND_NONE, 0 },
{ "Tor/Browser.h", "", "MPL-2.0", "", "", "a program", OPENHEADERS_KIND_NONE, 0 },
{ "i2p.h", "", "BSD-3-Clause", "", "i2pd", "SAM bridge on port 7656", OPENHEADERS_KIND_NONE, 0 },
{ "Freenet.h", "", "", "", "", "FCP on port 9481", OPENHEADERS_KIND_NONE, 0 },
{ "ZeroNet.h", "", "GPL-3.0", "", "", "WebSocket on port 43110", OPENHEADERS_KIND_NONE, 0 },
{ "GNUnet.h", "gnunet/gnunet_util_lib.h", "AGPL-3.0", "", "libgnunet-dev", "", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H },
{ "Tribler.h", "", "GPL-3.0", "", "", "local REST API", OPENHEADERS_KIND_NONE, 0 },
{ "Riffle.h", "", "", "", "", "a research design", OPENHEADERS_KIND_NONE, 0 },
{ "Ahmia.h", "", "", "", "", "a web search site", OPENHEADERS_KIND_NONE, 0 },
{ "OnionScan.h", "", "", "", "", "a command-line program", OPENHEADERS_KIND_NONE, 0 },
{ "TorBot.h", "", "GPL-3.0", "", "", "a command-line program", OPENHEADERS_KIND_NONE, 0 },
{ "MISP.h", "", "AGPL-3.0", "", "", "REST API", OPENHEADERS_KIND_NONE, 0 },
{ "yacy.h", "", "GPL-2.0", "", "", "HTTP API on port 8090", OPENHEADERS_KIND_NONE, 0 },
{ "Spectre.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "Phantom.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "Coral.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "IPFS.h", "", "MIT", "", "", "Kubo HTTP API on port 5001", OPENHEADERS_KIND_NONE, 0 },
{ "LBRY.h", "", "MIT", "", "", "JSON-RPC on port 5279", OPENHEADERS_KIND_NONE, 0 },
{ "openclaw.h", "", "", "", "", "no C interface; use its own network interface", OPENHEADERS_KIND_NONE, 0 },
{ "protocol.h", "", "", "", "", "not one specific header", OPENHEADERS_KIND_NONE, 0 },
'''

FILES['Code/Source/OpenHeaders/OpenHeaders.c'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/Detect.h>
#include <OpenHeaders/OpenHeaders.h>

#include <string.h>

static const OpenHeadersEntry s_entries[] = {
#include "Catalog.inl"
};

size_t OpenHeaders_Count(void)
{
    return sizeof(s_entries) / sizeof(s_entries[0]);
}

const OpenHeadersEntry* OpenHeaders_At(size_t index)
{
    return index < OpenHeaders_Count() ? &s_entries[index] : NULL;
}

const OpenHeadersEntry* OpenHeaders_Find(const char* name)
{
    size_t i;
    if (!name || !*name)
    {
        return NULL;
    }
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        if (strcmp(s_entries[i].requested, name) == 0 || strcmp(s_entries[i].header, name) == 0)
        {
            return &s_entries[i];
        }
    }
    return NULL;
}
'''

FILES['Code/opencrybridge_api_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Include/OpenCryBridge/BridgeAbi.h
    Include/OpenCryBridge/OpenCryBridgeBus.h
    Include/OpenCryBridge/OpenCryBridgeTypeIds.h
    Include/OpenHeaders/Detect.h
    Include/OpenHeaders/OpenHeaders.h
    Include/OpenHeaders/Posix.h
    Include/OpenHeaders/StandardC.h
    Include/OpenHeaders/WindowsApi.h
)
'''

FILES['Code/opencrybridge_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Source/Clients/CSharpScriptComponent.cpp
    Source/Clients/CSharpScriptComponent.h
    Source/Clients/Module.cpp
    Source/Clients/SystemComponent.cpp
    Source/Clients/SystemComponent.h
    Source/Cry/CryServices.cpp
    Source/Cry/CryServices.h
    Source/Host/DotNetHost.cpp
    Source/Host/DotNetHost.h
    Source/OpenHeaders/OpenHeaders.c
    Source/OpenHeaders/Catalog.inl
)

# These include system headers that must not be merged with other sources.
set(SKIP_UNITY_BUILD_INCLUSION_FILES
    Source/Host/DotNetHost.cpp
    Source/Cry/CryServices.cpp
    Source/OpenHeaders/OpenHeaders.c
)
'''

FILES['Headers/catalog.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
#
# requested | real header | license | vcpkg port | Debian/Ubuntu package | note
#
# "real header" is empty when it equals the requested name, and "-" when no such C or C++ header
# exists. Sections set the kind:
#   std     ISO C, always available             posix   POSIX or Unix system header
#   win     Windows SDK                         open    open-source library, permissive or weak copyleft
#   gpl     open source, GPL or AGPL: linking it changes the terms of a game that ships it
#   vendor  closed or registration-only SDK: detected if you already have it, never fetched
#   none    a program, protocol or non-C project: the note says how to reach it instead

[std]
assert.h
complex.h
ctype.h
errno.h
fenv.h
float.h
inttypes.h
iso646.h
limits.h
locale.h
math.h
setjmp.h
signal.h
stdalign.h
stdarg.h
stdatomic.h
stdbool.h
stddef.h
stdint.h
stdio.h
stdlib.h
stdnoreturn.h
string.h
tgmath.h
threads.h
time.h
uchar.h
wchar.h
wctype.h

[posix]
aio.h
alloca.h
argp.h
arpa/inet.h
cpio.h
dirent.h
dlfcn.h
fcntl.h
fmtmsg.h
fnmatch.h
ftw.h
getopt.h
glob.h
grp.h
iconv.h
langinfo.h
libgen.h
malloc.h
memory.h
monetary.h
mqueue.h
ndbm.h | | GPL-3.0 | | libgdbm-compat-dev | provided on Linux by GDBM
net/if.h
netdb.h
netinet/in.h
netinet/tcp.h
nl_types.h
poll.h
pthread.h
pwd.h
regex.h
sched.h
search.h
semaphore.h
spawn.h
strings.h
stropts.h | | | | | removed from glibc 2.30 and later
sys/ipc.h
sys/mman.h
sys/msg.h
sys/resource.h
sys/select.h
sys/sem.h
sys/shm.h
sys/socket.h
sys/stat.h
sys/statvfs.h
sys/time.h
sys/times.h
sys/types.h
sys/uio.h
sys/un.h
sys/utsname.h
sys/wait.h
syslog.h
tar.h
termios.h
trace.h | | | | | POSIX tracing, not implemented by Linux
ulimit.h
unistd.h
utime.h
utmpx.h
wordexp.h
tcp/ip.h | netinet/ip.h | | | | IP header; TCP is netinet/tcp.h

[win]
windows.h
windef.h
winbase.h
winuser.h
wingdi.h
winsock2.h
ws2tcpip.h
shlobj.h
shellapi.h
commdlg.h
mmsystem.h
rpc.h
zmouse.h
xinput.h
dsound.h
audioclient.h
d3d9.h
d3d11.h
dxgi.h
dos.h | | | | | DOS and old Windows compilers only

[open]
# Data formats
yaml.h | | MIT | libyaml | libyaml-dev
expat.h | | MIT | expat | libexpat1-dev
libxml/xml.h | libxml/parser.h | MIT | libxml2 | libxml2-dev
cbor.h | | MIT | libcbor | libcbor-dev
msgpack.h | | BSL-1.0 | msgpack-c | libmsgpack-dev
protobuf-c.h | protobuf-c/protobuf-c.h | BSD-2-Clause | protobuf-c | libprotobuf-c-dev
avro.h | | Apache-2.0 | avro-c | libavro-dev
bson.h | bson/bson.h | Apache-2.0 | libbson | libbson-dev
json-c/json.h | | MIT | json-c | libjson-c-dev
sqlite3.h | | blessing | sqlite3 | libsqlite3-dev
# Text
unicode/utypes.h | | Unicode-3.0 | icu | libicu-dev
pcre.h | pcre2.h | BSD-3-Clause | pcre2 | libpcre2-dev | PCRE2 replaces the retired PCRE
uuid/uuid.h | | BSD-3-Clause | libuuid | uuid-dev
harfbuzz/hb.h | hb.h | MIT | harfbuzz | libharfbuzz-dev
freetype/ft2build.h | ft2build.h | FTL | freetype | libfreetype-dev
# Audio
opus.h | opus/opus.h | BSD-3-Clause | opus | libopus-dev
vorbis/codec.h | | BSD-3-Clause | libvorbis | libvorbis-dev
flac.h | FLAC/all.h | BSD-3-Clause | libflac | libflac-dev
mpg123.h | | LGPL-2.1 | mpg123 | libmpg123-dev
alsa/asoundlib.h | | LGPL-2.1 | alsa | libasound2-dev
pulse/simple.h | | LGPL-2.1 | | libpulse-dev
al.h | AL/al.h | LGPL-2.0 | openal-soft | libopenal-dev
alc.h | AL/alc.h | LGPL-2.0 | openal-soft | libopenal-dev
opensl/sl.h | SLES/OpenSLES.h | Khronos | | | part of the Android NDK
sndfile.h | | LGPL-2.1 | libsndfile | libsndfile1-dev
samplerate.h | | BSD-2-Clause | libsamplerate | libsamplerate0-dev
soundtouch/SoundTouch.h | | LGPL-2.1 | soundtouch | libsoundtouch-dev
ladspa.h | | LGPL-2.1 | | ladspa-sdk
lv2/lv2plug.in/ns/lv2core/lv2.h | lv2/core/lv2.h | ISC | lv2 | lv2-dev
jack/jack.h | | LGPL-2.1 | jack2 | libjack-jackd2-dev
portaudio.h | | MIT | portaudio | portaudio19-dev
gsm.h | gsm/gsm.h | ISC | libgsm | libgsm1-dev
speex/speex.h | | BSD-3-Clause | speex | libspeex-dev
codec2.h | codec2/codec2.h | LGPL-2.1 | | libcodec2-dev
# Video and images
avcodec.h | libavcodec/avcodec.h | LGPL-2.1 | ffmpeg | libavcodec-dev | some build options make it GPL
avformat.h | libavformat/avformat.h | LGPL-2.1 | ffmpeg | libavformat-dev | some build options make it GPL
swscale.h | libswscale/swscale.h | LGPL-2.1 | ffmpeg | libswscale-dev | some build options make it GPL
stb_image.h | | MIT | stb | libstb-dev
stb_image_write.h | | MIT | stb | libstb-dev
png.h | | libpng-2.0 | libpng | libpng-dev
jpeglib.h | | IJG | libjpeg-turbo | libjpeg-dev
tiff.h | | libtiff | tiff | libtiff-dev
leptonica/allheaders.h | | BSD-2-Clause | leptonica | libleptonica-dev
tesseract/capi.h | | Apache-2.0 | tesseract | libtesseract-dev
libraw/libraw.h | | LGPL-2.1 | libraw | libraw-dev
libvips/header.h | vips/vips.h | LGPL-2.1 | libvips | libvips-dev
gd.h | | GD | libgd | libgd-dev
cairo.h | cairo/cairo.h | LGPL-2.1 | cairo | libcairo2-dev
cairo-pdf.h | cairo/cairo-pdf.h | LGPL-2.1 | cairo | libcairo2-dev
ImageMagick/magick.h | MagickWand/MagickWand.h | ImageMagick | imagemagick | libmagickwand-dev
opencv2/core.h | opencv2/core.hpp | Apache-2.0 | opencv4 | libopencv-dev
opencv2/imgproc.h | opencv2/imgproc.hpp | Apache-2.0 | opencv4 | libopencv-dev
opencv2/highgui.h | opencv2/highgui.hpp | Apache-2.0 | opencv4 | libopencv-dev
podofo.h | podofo/podofo.h | LGPL-2.0 | podofo | libpodofo-dev
cups/cups.h | | Apache-2.0 | | libcups2-dev
# Graphics, windows, interface
GL/gl.h | | MIT | opengl | libgl-dev
opengl/gl.h | GL/gl.h | MIT | opengl | libgl-dev
GL/glu.h | | SGI-B-2.0 | glu | libglu1-mesa-dev
GL/glext.h | | MIT | opengl-registry | libgl-dev
vulkan/vulkan.h | | Apache-2.0 | vulkan-headers | libvulkan-dev
opencl.h | CL/cl.h | Apache-2.0 | opencl | opencl-headers
opencl/cl.h | CL/cl.h | Apache-2.0 | opencl | opencl-headers
X11/Xlib.h | | MIT | libx11 | libx11-dev
glib.h | | LGPL-2.1 | glib | libglib2.0-dev
gtk/gtk.h | | LGPL-2.1 | gtk | libgtk-4-dev
SDL2/SDL.h | | Zlib | sdl2 | libsdl2-dev
GLFW/glfw3.h | | Zlib | glfw3 | libglfw3-dev
imgui.h | | MIT | imgui | libimgui-dev | O3DE has an ImGui Gem
imgui_impl_win32.h | | MIT | imgui | libimgui-dev
imgui_impl_opengl3.h | | MIT | imgui | libimgui-dev
nuklear.h | | MIT | nuklear |
# Physics, robotics, assets
box2d/box2d.h | | MIT | box2d | libbox2d-dev
bullet/btBulletCollisionCommon.h | btBulletCollisionCommon.h | Zlib | bullet3 | libbullet-dev
bullet/btBulletDynamicsCommon.h | btBulletDynamicsCommon.h | Zlib | bullet3 | libbullet-dev
ode/ode.h | | BSD-3-Clause | ode | libode-dev
chipmunk/chipmunk.h | | MIT | chipmunk | chipmunk-dev
mujoco/mjdata.h | | Apache-2.0 | mujoco |
gazebo/gazebo.h | gz/sim/Server.hh | Apache-2.0 | | | Gazebo Classic is retired; O3DE has ROS 2 Gems
ros/ros.h | rclcpp/rclcpp.hpp | Apache-2.0 | | | ROS 2 replaces ROS 1; O3DE has a ROS 2 Gem
ompl/base/StateSpace.h | | BSD-3-Clause | ompl | libompl-dev
assimp/Importer.h | assimp/Importer.hpp | BSD-3-Clause | assimp | libassimp-dev
assimp/scene.h | | BSD-3-Clause | assimp | libassimp-dev
assimp/assimp.h | assimp/cimport.h | BSD-3-Clause | assimp | libassimp-dev
lib3mf.h | | BSD-2-Clause | lib3mf | lib3mf-dev
physfs.h | | Zlib | physfs | libphysfs-dev
physicsfs.h | physfs.h | Zlib | physfs | libphysfs-dev | same library as physfs.h
# Scripting
lua.h | | MIT | lua | liblua5.4-dev | O3DE already embeds Lua
lualib.h | | MIT | lua | liblua5.4-dev
lauxlib.h | | MIT | lua | liblua5.4-dev
python.h | Python.h | PSF-2.0 | python3 | python3-dev | O3DE already embeds Python
mono/metadata/assembly.h | | MIT | | libmono-2.0-dev | this Gem hosts modern .NET instead
# Compression, network, security
zlib.h | | Zlib | zlib | zlib1g-dev
miniz.h | | MIT | miniz | libminiz-dev
archive.h | | BSD-2-Clause | libarchive | libarchive-dev
curl/curl.h | | curl | curl | libcurl4-openssl-dev
openssl/ssl.h | | Apache-2.0 | openssl | libssl-dev
net/enet.h | enet/enet.h | MIT | enet | libenet-dev
secp256k1.h | | MIT | secp256k1 | libsecp256k1-dev
ed25519.h | sodium.h | ISC | libsodium | libsodium-dev | libsodium provides Ed25519
sofia-sip/sip.h | | LGPL-2.1 | | libsofia-sip-ua-dev
bitcoin/block.h | | MIT | | | Bitcoin Core source tree, not an installed library
# Maps, science, medicine
gdal.h | | MIT | gdal | libgdal-dev
ogr_api.h | | MIT | gdal | libgdal-dev
proj_api.h | proj.h | MIT | proj | libproj-dev | proj_api.h was removed in PROJ 8
geos_c.h | | LGPL-2.1 | geos | libgeos-dev
liblas/capi/liblas.h | | BSD-3-Clause | liblas | liblas-c-dev | PDAL is the maintained successor
shapefil.h | | MIT | shapelib | libshp-dev
mapserver.h | mapserver/mapserver.h | MIT | | libmapserver-dev
sosi.h | | MIT | | | FYBA
dcmtk/dcmdata/dctk.h | | BSD-3-Clause | dcmtk | libdcmtk-dev
itkImage.h | | Apache-2.0 | itk | libinsighttoolkit5-dev
vtk.h | vtkVersion.h | BSD-3-Clause | vtk | libvtk9-dev
openslide.h | openslide/openslide.h | LGPL-2.1 | openslide | libopenslide-dev
htslib/sam.h | | MIT | htslib | libhts-dev | also reads BAM
bam.h | htslib/sam.h | MIT | htslib | libhts-dev
vcf.h | htslib/vcf.h | MIT | htslib | libhts-dev
fasta.h | htslib/faidx.h | MIT | htslib | libhts-dev
gromacs/trajectory.h | gromacs/trajectory/trajectoryframe.h | LGPL-2.1 | | libgromacs-dev
SoapySDR/Device.h | | BSL-1.0 | | libsoapysdr-dev
# Machine learning and quantum
tensorflow/c/c_api.h | | Apache-2.0 | |
onnxruntime_c_api.h | | MIT | onnxruntime | libonnxruntime-dev
tvm/runtime/c_runtime_api.h | | Apache-2.0 | |
libtorch/torch.h | torch/torch.h | BSD-3-Clause | libtorch | libtorch-dev
mxnet/c_api.h | | Apache-2.0 | | | the project is retired
QuEST.h | quest.h | MIT | |
# Embedded and industrial
freertos/FreeRTOS.h | FreeRTOS.h | MIT | |
freertos/task.h | task.h | MIT | |
freertos/queue.h | queue.h | MIT | |
freertos/semphr.h | semphr.h | MIT | |
rtems.h | | BSD-2-Clause | |
zephyr/kernel.h | | Apache-2.0 | |
contiki.h | | BSD-3-Clause | |
ucos_ii.h | | Apache-2.0 | |
xenomai/rtdm.h | rtdm/rtdm.h | LGPL-2.1 | | libxenomai-dev
dnp3.h | opendnp3/DNP3Manager.h | Apache-2.0 | | | archived upstream
mbmaster.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | libmodbus covers the master role
mb_slave.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | libmodbus covers the slave role
modbus_solar.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | SunSpec registers over Modbus
opcua.h | open62541/server.h | MPL-2.0 | open62541 | libopen62541-dev
csp/csp.h | | MIT | |
libsgp4/sgp4.h | SGP4.h | Apache-2.0 | |
energyplus/api.h | EnergyPlus/api/runtime.h | BSD-3-Clause | |
# Systems
fuse.h | fuse3/fuse.h | LGPL-2.1 | libfuse | libfuse3-dev
libvirt/libvirt.h | | LGPL-2.1 | libvirt | libvirt-dev
xen/xen.h | | MIT | | libxen-dev
libsolv/solver.h | solv/solver.h | BSD-3-Clause | | libsolv-dev
ostree.h | ostree-1/ostree.h | LGPL-2.0 | | libostree-dev
snapd-glib.h | snapd-glib/snapd-glib.h | LGPL-2.0 | | libsnapd-glib-dev
flatpak.h | flatpak/flatpak.h | LGPL-2.1 | | libflatpak-dev
libpaper.h | paper.h | LGPL-2.1 | | libpaper-dev
# Consoles, from community toolchains
ogc/gx.h | | Zlib | | | devkitPro libogc: GameCube and Wii
nds.h | | Zlib | | | devkitPro libnds: Nintendo DS
3ds.h | | Zlib | | | devkitPro libctru: Nintendo 3DS
switch.h | | ISC | | | devkitPro libnx: Nintendo Switch homebrew
libdragon.h | | Unlicense | | | Nintendo 64
ps2sdk.h | kernel.h | AFL-2.0 | | | ps2dev: PlayStation 2
z88dk.h | | Clarified Artistic | | | Z80 machines
nova/nova.h | libnova/libnova.h | LGPL-2.0 | | libnova-dev
freeswitch.h | switch.h | MPL-1.1 | | | MPL
zfs.h | libzfs.h | CDDL-1.0 | | libzfslinux-dev | CDDL
immintrin.h | | | | | compiler intrinsics, x86 only

[gpl]
ao/ao.h | | GPL-2.0 | | libao-dev
rubberband/RubberBandStretcher.h | | GPL-2.0 | rubberband | librubberband-dev
gnuradio/fft/fft.h | | GPL-3.0 | | gnuradio-dev
gnss-sdr.h | - | GPL-3.0 | | gnss-sdr | a program; it streams results over UDP
gpredict.h | - | GPL-2.0 | | gpredict | a program; it has a TCP control port
pHash.h | | GPL-3.0 | | libphash0-dev
ch.h | | GPL-3.0 | | | ChibiOS/RT
rtai.h | | GPL-2.0 | |
libiec61850.h | iec61850_client.h | GPL-3.0 | |
lib60870.h | cs104_connection.h | GPL-3.0 | |
ethercat.h | | GPL-2.0 | | | SOEM
profinet.h | pnet_api.h | GPL-3.0 | | | p-net
gbdk.h | gb/gb.h | GPL-2.0 | | | GBDK-2020, with a linking exception
qemu/qemu-common.h | qemu-plugin.h | GPL-2.0 | | | QEMU has no library; its plugin header is public
ntfs-3g/ntfs.h | ntfs-3g/volume.h | GPL-2.0 | | ntfs-3g-dev
ext2fs/ext2fs.h | | GPL-2.0 | | libext2fs-dev
asterisk.h | | GPL-2.0 | | asterisk-dev
ortp/ortp.h | | AGPL-3.0 | | libortp-dev
poppler.h | poppler/cpp/poppler-document.h | GPL-2.0 | poppler | libpoppler-cpp-dev
mupdf/fitz.h | | AGPL-3.0 | libmupdf | libmupdf-dev
rpm/rpmlib.h | | GPL-2.0 | | librpm-dev
dpkg/dpkg.h | | GPL-2.0 | | libdpkg-dev
dcraw.h | libraw/libraw.h | GPL-2.0 | libraw | libraw-dev | dcraw is one C file; LibRaw is its library form
openscad.h | - | GPL-2.0 | | openscad | a program: call it and import the STL or 3MF result

[vendor]
FMOD/fmod.h | fmod.h | proprietary | | | O3DE has a MiniAudio Gem as an open choice
cuda_runtime.h | | proprietary | | | OpenCL and Vulkan compute are open
vxworks.h | vxWorks.h | proprietary | |
vmware.h | - | proprietary | | | open-vm-tools covers the guest side
psxsdk.h | - | mixed | | | use PSn00bSDK (MPL-2.0)
libultra.h | ultra64.h | proprietary | | | use libdragon

[none]
hstl.h | - | | | | STL files: import through Assimp
gcode.h | - | | | | a text format, one command per line
sdlang.h | - | | | | a text format
ilbc.h | - | BSD-3-Clause | | | part of the WebRTC source tree
vbox.h | - | GPL-3.0 | | | VirtualBox offers a web service and COM interface
darknet.h | - | public domain | | | source tree only; ONNX Runtime is packaged
satnogs.h | - | AGPL-3.0 | | | REST API
libgreenstar.h | - | | | | no public project found
sunspec.h | - | | | | register maps read over Modbus
openadr.h | - | | | | XML or JSON over HTTPS
plc.h | - | | | | IEC 61131-3: use Modbus or OPC UA
scada.h | - | | | | a kind of system: use OPC UA, Modbus or DNP3
projectq.h | - | Apache-2.0 | | | a Python package
cirq.h | - | Apache-2.0 | | | a Python package
qiskit/qasm.h | - | Apache-2.0 | | | OpenQASM is a text format
qsharp.h | - | MIT | | | a language with a Python package
monero/crypto.h | - | BSD-3-Clause | | | JSON-RPC to a wallet daemon
web3.h | - | | | | JSON-RPC to an Ethereum node
solana.h | - | Apache-2.0 | | | JSON-RPC to a node
ripple/ledger.h | - | ISC | | | JSON-RPC or WebSocket to rippled
hyperledger/fabric.h | - | Apache-2.0 | | | gRPC gateway
BlockEmulator.h | - | | | | a research program in Go
GeoChain.h | - | | | | no public C interface found
NeuChain.h | - | | | | a research program
OpenSimulator.h | - | BSD-3-Clause | | | C# server: use the libremetaverse NuGet package
Aurora-Sim.h | - | BSD-3-Clause | | | C# OpenSimulator fork
Halcyon.h | - | BSD-3-Clause | | | C# OpenSimulator fork
libopenmetaverse.h | - | BSD-3-Clause | | | C#: reference it from a script project
libremetaverse.h | - | BSD-3-Clause | | | C#: NuGet package LibreMetaverse
VOS.h | - | | | | no public C interface found
PyOGP.h | - | Apache-2.0 | | | a Python package
Corrade.h | - | | | | HTTP and MQTT interface; the C++ library of this name is unrelated
XMPP.h | strophe.h | MIT | | libstrophe-dev | libstrophe is a C client for XMPP
Subway.h | - | GPL-3.0 | | | a chat program: speak XMPP or IRC to it
Empathy.h | - | GPL-2.0 | | | a chat program: speak XMPP or IRC to it
Instantbird.h | - | MPL-2.0 | | | a chat program: speak XMPP or IRC to it
Matrioshka.h | - | | | | no public C interface found
irc.h | libircclient.h | LGPL-3.0 | | libircclient-dev | a line-based text protocol
bbs.h | - | | | | Telnet or SSH with ANSI text
tor.h | - | BSD-3-Clause | | tor | SOCKS5 on 9050 and a control port on 9051
Tor/Browser.h | - | MPL-2.0 | | | a program
i2p.h | - | BSD-3-Clause | | i2pd | SAM bridge on port 7656
Freenet.h | - | | | | FCP on port 9481
ZeroNet.h | - | GPL-3.0 | | | WebSocket on port 43110
GNUnet.h | gnunet/gnunet_util_lib.h | AGPL-3.0 | | libgnunet-dev
Tribler.h | - | GPL-3.0 | | | local REST API
Riffle.h | - | | | | a research design
Ahmia.h | - | | | | a web search site
OnionScan.h | - | | | | a command-line program
TorBot.h | - | GPL-3.0 | | | a command-line program
MISP.h | - | AGPL-3.0 | | | REST API
yacy.h | - | GPL-2.0 | | | HTTP API on port 8090
Spectre.h | - | | | | several unrelated projects use this name
Phantom.h | - | | | | several unrelated projects use this name
Coral.h | - | | | | several unrelated projects use this name
IPFS.h | - | MIT | | | Kubo HTTP API on port 5001
LBRY.h | - | MIT | | | JSON-RPC on port 5279
openclaw.h | - | | | | no C interface; use its own network interface
protocol.h | - | | | | not one specific header
'''

FILES['LICENSE.txt'] = '''
OpenCryBridge is available under either of these licenses, at your choice:

  * Apache License, Version 2.0   https://www.apache.org/licenses/LICENSE-2.0
  * MIT License                   (text below)

This matches Open 3D Engine. SPDX-License-Identifier: Apache-2.0 OR MIT

Scripts/import_sbox.py downloads s&box sources, Copyright (c) 2025 Facepunch Studios Ltd, which are
MIT-licensed, and stores their license beside them in External/sbox. They are not part of this
repository. If you distribute a build that contains them, include External/sbox/LICENSE.md and the
notices in External/sbox/thirdpartylegalnotices.

----------------------------------------------------------------------------------------------------
MIT License

Copyright (c) 2026 OpenCryBridge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''

FILES['Managed/OpenCry.Managed/Abi.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Mirror of Code/Include/OpenCryBridge/BridgeAbi.h. Field order and types must match exactly.
using System.Numerics;
using System.Runtime.InteropServices;

namespace OpenCry;

[StructLayout(LayoutKind.Sequential)]
public struct NativeTransform
{
    public Vector3 Position;
    public Quaternion Rotation;
    public float Scale;
}

[StructLayout(LayoutKind.Sequential)]
internal struct NativeRayHit
{
    public ulong Entity;
    public Vector3 Position;
    public Vector3 Normal;
    public float Distance;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct HostApi
{
    public const uint CurrentVersion = 1;

    public uint Version;
    public uint Size;
    public void* Context;

    public delegate* unmanaged<void*, int, byte*, void> Log;
    public delegate* unmanaged<void*, byte*, int> ExecuteCommand;
    public delegate* unmanaged<void*, byte*, byte*, int, int> GetCVar;

    public delegate* unmanaged<void*, ulong, int> EntityExists;
    public delegate* unmanaged<void*, ulong, byte*, int, int> EntityName;
    public delegate* unmanaged<void*, byte*, ulong> EntityFind;
    public delegate* unmanaged<void*, ulong, ulong> EntityParent;

    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> GetTransforms;
    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> SetTransforms;

    public delegate* unmanaged<void*, Vector3, Vector3, float, ulong, NativeRayHit*, int> Raycast;
    public delegate* unmanaged<void*, ulong, Vector3*, int> GetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> SetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> ApplyImpulse;

    public delegate* unmanaged<void*, byte*, float> GetInput;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct ManagedApi
{
    public uint Version;
    public uint Size;

    public delegate* unmanaged<byte*, int> LoadScripts;
    public delegate* unmanaged<ulong, byte*, byte*, ulong> Create;
    public delegate* unmanaged<ulong, void> Destroy;
    public delegate* unmanaged<ulong, int, int> SetEnabled;
    public delegate* unmanaged<ulong, byte*, byte*, int> SetProperty;
    public delegate* unmanaged<ulong, byte*, byte*, int, int> GetProperty;
    public delegate* unmanaged<byte*, int, int> DescribeTypes;
    public delegate* unmanaged<double, float, void> Tick;
    public delegate* unmanaged<float, void> FixedTick;
    public delegate* unmanaged<void> Shutdown;
}
'''

FILES['Managed/OpenCry.Managed/Behaviour.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
namespace OpenCry;

/// <summary>Makes a field or property editable in the O3DE Inspector.</summary>
[AttributeUsage(AttributeTargets.Field | AttributeTargets.Property)]
public sealed class ExposedAttribute : Attribute;

/// <summary>Base class for C# scripts attached to an O3DE entity.</summary>
public abstract class Behaviour
{
    internal ulong InstanceId;
    internal bool Started;
    internal bool Active;
    internal bool Faulted;

    public Entity Entity { get; internal set; }

    /// <summary>False after the script or its entity was destroyed.</summary>
    public bool IsAlive => InstanceId != 0;

    public bool Enabled
    {
        get => Active;
        set => ScriptRuntime.SetEnabled(InstanceId, value);
    }

    /// <summary>Runs once, right after properties are set.</summary>
    protected internal virtual void OnAwake() { }
    protected internal virtual void OnEnabled() { }
    /// <summary>Runs once, before the first update.</summary>
    protected internal virtual void OnStart() { }
    protected internal virtual void OnUpdate() { }
    /// <summary>Runs once per physics step.</summary>
    protected internal virtual void OnFixedUpdate() { }
    protected internal virtual void OnDisabled() { }
    protected internal virtual void OnDestroy() { }
    /// <summary>Runs on the new instance after a code change was applied.</summary>
    protected internal virtual void OnReloaded() { }
}
'''

FILES['Managed/OpenCry.Managed/Bridge.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Text;

namespace OpenCry;

/// <summary>Entry points called by the native host. No exception may leave this class.</summary>
internal static unsafe class Bridge
{
    [UnmanagedCallersOnly]
    public static int Initialize(HostApi* host, ManagedApi* managed)
    {
        if (host->Version != HostApi.CurrentVersion || host->Size != sizeof(HostApi) || managed->Size != sizeof(ManagedApi))
            return 0;

        Engine.Attach(*host);
        // Companion assemblies such as OpenCry.Sandbox sit beside this one but are not in its deps.json.
        var context = AssemblyLoadContext.GetLoadContext(typeof(Bridge).Assembly)!;
        context.Resolving -= ResolveBeside;
        context.Resolving += ResolveBeside;

        managed->Version = HostApi.CurrentVersion;
        managed->LoadScripts = &LoadScripts;
        managed->Create = &Create;
        managed->Destroy = &Destroy;
        managed->SetEnabled = &SetEnabled;
        managed->SetProperty = &SetProperty;
        managed->GetProperty = &GetProperty;
        managed->DescribeTypes = &DescribeTypes;
        managed->Tick = &Tick;
        managed->FixedTick = &FixedTick;
        managed->Shutdown = &Shutdown;
        return 1;
    }

    private static System.Reflection.Assembly? ResolveBeside(AssemblyLoadContext context, System.Reflection.AssemblyName name)
    {
        var path = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
        return File.Exists(path) ? context.LoadFromAssemblyPath(path) : null;
    }

    [UnmanagedCallersOnly]
    private static int LoadScripts(byte* path) => Guard(() => ScriptRuntime.Load(Utf8(path)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static ulong Create(ulong entity, byte* type, byte* json) =>
        Guard(() => ScriptRuntime.Create(new Entity(entity), Utf8(type), json == null ? null : Utf8(json)));

    [UnmanagedCallersOnly]
    private static void Destroy(ulong id) => Guard(() => { ScriptRuntime.Destroy(id); return 0; });

    [UnmanagedCallersOnly]
    private static int SetEnabled(ulong id, int enabled) => Guard(() => ScriptRuntime.SetEnabled(id, enabled != 0) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int SetProperty(ulong id, byte* name, byte* value) =>
        Guard(() => ScriptRuntime.SetProperty(id, Utf8(name), Utf8(value)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int GetProperty(ulong id, byte* name, byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.GetProperty(id, Utf8(name)), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static int DescribeTypes(byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.DescribeTypes(), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static void Tick(double now, float delta) => Guard(() => { ScriptRuntime.Tick(now, delta); return 0; });

    [UnmanagedCallersOnly]
    private static void FixedTick(float delta) => Guard(() => { ScriptRuntime.FixedTick(delta); return 0; });

    [UnmanagedCallersOnly]
    private static void Shutdown() => Guard(() => { ScriptRuntime.Shutdown(); return 0; });

    private static string Utf8(byte* text) => Marshal.PtrToStringUTF8((nint)text) ?? "";

    private static int CopyOut(string? text, byte* buffer, int capacity)
    {
        if (text is null) return -1;
        var bytes = Encoding.UTF8.GetBytes(text);
        if (buffer != null && capacity > 0)
        {
            var count = Math.Min(bytes.Length, capacity - 1);
            bytes.AsSpan(0, count).CopyTo(new Span<byte>(buffer, count));
            buffer[count] = 0;
        }
        return bytes.Length;
    }

    private static T Guard<T>(Func<T> call, T failure = default!)
    {
        try { return call(); }
        catch (Exception e)
        {
            Log.Error(e.ToString());
            return failure;
        }
    }
}
'''

FILES['Managed/OpenCry.Managed/Engine.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text;

namespace OpenCry;

/// <summary>Calls from C# into O3DE. Values here are in O3DE units: metres, Z up, Y forward.</summary>
public static unsafe class Engine
{
    private static HostApi _api;
    private static bool _attached;

    internal static void Attach(in HostApi api) { _api = api; _attached = true; }
    internal static void Detach() => _attached = false;

    private static ref readonly HostApi Api
    {
        get
        {
            if (!_attached) throw new InvalidOperationException("The engine is not attached.");
            return ref _api;
        }
    }

    internal static void WriteLog(int level, string message)
    {
        if (!_attached) { Console.Error.WriteLine(message); return; }
        fixed (byte* text = Encode(message)) _api.Log(_api.Context, level, text);
    }

    /// <summary>Runs a console command through the engine console.</summary>
    public static bool Execute(string command)
    {
        fixed (byte* text = Encode(command)) return Api.ExecuteCommand(_api.Context, text) != 0;
    }

    public static string? GetCVar(string name)
    {
        fixed (byte* text = Encode(name))
        {
            var pinned = text;
            return ReadString((buffer, capacity) => _api.GetCVar(_api.Context, pinned, buffer, capacity));
        }
    }

    internal static bool Exists(ulong id) => _attached && _api.EntityExists(_api.Context, id) != 0;
    internal static string? Name(ulong id) => ReadString((buffer, capacity) => Api.EntityName(_api.Context, id, buffer, capacity));
    internal static ulong Parent(ulong id) => Api.EntityParent(_api.Context, id);
    internal static ulong Find(string name)
    {
        fixed (byte* text = Encode(name)) return Api.EntityFind(_api.Context, text);
    }

    /// <summary>Reads many world transforms in one call. Returns how many entities had one.</summary>
    public static int GetTransforms(ReadOnlySpan<Entity> entities, Span<NativeTransform> results)
    {
        if (results.Length < entities.Length) throw new ArgumentException("Too small.", nameof(results));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* output = results)
            return Api.GetTransforms(_api.Context, (ulong*)ids, output, entities.Length);
    }

    /// <summary>Writes many world transforms in one call. Returns how many were applied.</summary>
    public static int SetTransforms(ReadOnlySpan<Entity> entities, ReadOnlySpan<NativeTransform> values)
    {
        if (values.Length < entities.Length) throw new ArgumentException("Too small.", nameof(values));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* input = values)
            return Api.SetTransforms(_api.Context, (ulong*)ids, input, entities.Length);
    }

    /// <summary>Casts a ray through the default physics scene. Returns null when nothing is hit.</summary>
    public static RayHit? Raycast(Vector3 start, Vector3 direction, float distance, Entity ignore = default)
    {
        if (direction == Vector3.Zero || distance <= 0) return null;
        NativeRayHit hit;
        return Api.Raycast(_api.Context, start, Vector3.Normalize(direction), distance, ignore.Id, &hit) != 0
            ? new RayHit(new Entity(hit.Entity), hit.Position, hit.Normal, hit.Distance)
            : null;
    }

    internal static Vector3 GetVelocity(ulong id)
    {
        Vector3 value;
        return Api.GetVelocity(_api.Context, id, &value) != 0 ? value : Vector3.Zero;
    }

    internal static bool SetVelocity(ulong id, Vector3 value) => Api.SetVelocity(_api.Context, id, value) != 0;
    internal static bool ApplyImpulse(ulong id, Vector3 value) => Api.ApplyImpulse(_api.Context, id, value) != 0;

    /// <summary>Value of an O3DE input channel, for example "keyboard_key_alphanumeric_W".</summary>
    public static float GetInput(string channel)
    {
        fixed (byte* text = Encode(channel)) return Api.GetInput(_api.Context, text);
    }

    private static byte[] Encode(string text)
    {
        var bytes = new byte[Encoding.UTF8.GetByteCount(text) + 1];
        Encoding.UTF8.GetBytes(text, bytes);
        return bytes;
    }

    private delegate int Reader(byte* buffer, int capacity);

    private static string? ReadString(Reader read)
    {
        var buffer = new byte[256];
        while (true)
        {
            int length;
            fixed (byte* pointer = buffer) length = read(pointer, buffer.Length);
            if (length < 0) return null;
            if (length < buffer.Length) return Encoding.UTF8.GetString(buffer, 0, length);
            buffer = new byte[length + 1];
        }
    }
}

public readonly record struct RayHit(Entity Entity, Vector3 Position, Vector3 Normal, float Distance);

public static class Log
{
    public static void Info(object? message) => Engine.WriteLog(0, message?.ToString() ?? "null");
    public static void Warning(object? message) => Engine.WriteLog(1, message?.ToString() ?? "null");
    public static void Error(object? message) => Engine.WriteLog(2, message?.ToString() ?? "null");
}

/// <summary>Refers to an O3DE entity. O3DE owns it; this stays safe to hold after it is destroyed.</summary>
[StructLayout(LayoutKind.Sequential)]
public readonly record struct Entity(ulong Id)
{
    public bool IsValid => Id != 0 && Engine.Exists(Id);
    public string Name => Engine.Name(Id) ?? "";
    public Entity Parent => new(Engine.Parent(Id));

    public static Entity Find(string name) => new(Engine.Find(name));

    /// <summary>World transform, or identity when the entity is gone.</summary>
    public NativeTransform Transform
    {
        get
        {
            Span<NativeTransform> result = [new() { Rotation = Quaternion.Identity, Scale = 1 }];
            Engine.GetTransforms([this], result);
            return result[0];
        }
    }

    /// <summary>Returns false when the entity is gone.</summary>
    public bool SetTransform(in NativeTransform value) => Engine.SetTransforms([this], [value]) == 1;

    /// <summary>Rigid body velocity, or zero without a rigid body.</summary>
    public Vector3 Velocity => Engine.GetVelocity(Id);
    public bool SetVelocity(Vector3 value) => Engine.SetVelocity(Id, value);

    public bool ApplyImpulse(Vector3 impulse) => Engine.ApplyImpulse(Id, impulse);

    public T? GetBehaviour<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>().FirstOrDefault();
    public IEnumerable<T> GetBehaviours<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>();
}
'''

FILES['Managed/OpenCry.Managed/OpenCry.Managed.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <RootNamespace>OpenCry</RootNamespace>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <!-- Produces the runtimeconfig.json that the native host starts from. -->
    <EnableDynamicLoading>true</EnableDynamicLoading>
    <RollForward>LatestMajor</RollForward>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Microsoft.CodeAnalysis.CSharp" Version="5.0.0" />
  </ItemGroup>
</Project>
'''

FILES['Managed/OpenCry.Managed/Properties.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Collections.Concurrent;
using System.Globalization;
using System.Numerics;
using System.Reflection;

namespace OpenCry;

/// <summary>A script member shown in the Inspector: [Exposed], or any attribute named PropertyAttribute.</summary>
internal sealed class ExposedMember
{
    private readonly MemberInfo _member;
    private ExposedMember(MemberInfo member) => _member = member;

    public string Name => _member.Name;
    public Type Type => _member is PropertyInfo p ? p.PropertyType : ((FieldInfo)_member).FieldType;
    public object? Get(object target) => _member is PropertyInfo p ? p.GetValue(target) : ((FieldInfo)_member).GetValue(target);

    public void Set(object target, object? value)
    {
        if (_member is PropertyInfo p) p.SetValue(target, value);
        else ((FieldInfo)_member).SetValue(target, value);
    }

    public static ExposedMember? Find(Type type, string name) => All(type).FirstOrDefault(m => m.Name == name);

    public static IEnumerable<ExposedMember> All(Type type)
    {
        for (var t = type; t is not null && t != typeof(Behaviour); t = t.BaseType)
        {
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            foreach (var member in t.GetMembers(flags))
            {
                if (member is not FieldInfo && member is not PropertyInfo { CanRead: true, CanWrite: true }) continue;
                if (member.CustomAttributes.Any(a => a.AttributeType == typeof(ExposedAttribute) || a.AttributeType.Name == "PropertyAttribute"))
                    yield return new ExposedMember(member);
            }
        }
    }
}

/// <summary>Converts property values to and from the text stored in O3DE prefabs.</summary>
public static class PropertyText
{
    private static readonly CultureInfo Culture = CultureInfo.InvariantCulture;
    private static readonly ConcurrentDictionary<Type, (Func<string, object> Parse, Func<object, string> Format)> Custom = [];

    public static void Register<T>(Func<string, T> parse, Func<T, string> format) where T : notnull =>
        Custom[typeof(T)] = (text => parse(text), value => format((T)value));

    public static object? Parse(Type type, string text)
    {
        if (Nullable.GetUnderlyingType(type) is { } inner) return text.Length == 0 ? null : Parse(inner, text);
        if (Custom.TryGetValue(type, out var custom)) return custom.Parse(text);
        if (type == typeof(string)) return text;
        if (type.IsEnum) return Enum.Parse(type, text, ignoreCase: true);
        if (type == typeof(Entity)) return new Entity(ulong.Parse(text, Culture));
        if (type == typeof(Guid)) return Guid.Parse(text);
        if (type == typeof(Vector2)) { var f = Floats(text, 2); return new Vector2(f[0], f[1]); }
        if (type == typeof(Vector3)) { var f = Floats(text, 3); return new Vector3(f[0], f[1], f[2]); }
        if (type == typeof(Quaternion)) { var f = Floats(text, 4); return new Quaternion(f[0], f[1], f[2], f[3]); }
        if (typeof(IConvertible).IsAssignableFrom(type)) return Convert.ChangeType(text, type, Culture);
        throw new NotSupportedException($"{type.Name} cannot be edited as text.");
    }

    public static string Format(object? value) => value switch
    {
        null => "",
        _ when Custom.TryGetValue(value.GetType(), out var custom) => custom.Format(value),
        Entity e => e.Id.ToString(Culture),
        Vector2 v => Join(v.X, v.Y),
        Vector3 v => Join(v.X, v.Y, v.Z),
        Quaternion q => Join(q.X, q.Y, q.Z, q.W),
        IFormattable f => f.ToString(null, Culture),
        _ => value.ToString() ?? "",
    };

    public static string Join(params ReadOnlySpan<float> values)
    {
        var parts = new string[values.Length];
        for (var i = 0; i < parts.Length; i++) parts[i] = values[i].ToString("R", Culture);
        return string.Join(',', parts);
    }

    public static float[] Floats(string text, int count)
    {
        var values = text.Split([',', ' '], StringSplitOptions.RemoveEmptyEntries).Select(p => float.Parse(p, Culture)).ToArray();
        return values.Length == count ? values : throw new FormatException($"Expected {count} numbers in '{text}'.");
    }
}
'''

FILES['Managed/OpenCry.Managed/ScriptRuntime.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Text.Json;

namespace OpenCry;

/// <summary>Owns loaded scripts and their instances, and runs their lifecycle.</summary>
public static class ScriptRuntime
{
    private static readonly SortedDictionary<ulong, Behaviour> Instances = [];
    private static readonly Dictionary<Entity, List<Behaviour>> ByEntity = [];
    private static ulong _nextId = 1;
    private static ScriptAssembly? _scripts;
    private static ScriptSource? _source;

    internal static string RuntimeDirectory { get; } = Path.GetDirectoryName(typeof(ScriptRuntime).Assembly.Location)!;

    /// <summary>Raised before updates with the current time and the frame or step length.</summary>
    public static event Action<double, float>? BeforeUpdate;

    public static double Now { get; private set; }
    public static float Delta { get; private set; }

    public static IReadOnlyList<Behaviour> BehavioursOn(Entity entity) =>
        ByEntity.TryGetValue(entity, out var list) ? list.ToArray() : [];

    // ---- Loading -------------------------------------------------------------------------

    internal static bool Load(string path)
    {
        _source = new ScriptSource(path);
        return _source.Build() is { } image && Apply(image);
    }

    /// <summary>Swaps in new code. On any failure the old code keeps running.</summary>
    internal static bool Apply(ScriptImage image)
    {
        ScriptAssembly next;
        try { next = new ScriptAssembly(image); }
        catch (Exception e)
        {
            Log.Error($"C# scripts could not be loaded, keeping the previous version. {e.Message}");
            return false;
        }

        var replacements = new Dictionary<Behaviour, Behaviour>(ReferenceEqualityComparer.Instance);
        try
        {
            foreach (var old in Instances.Values)
            {
                var type = next.Find(old.GetType().FullName!)
                    ?? throw new InvalidOperationException($"{old.GetType().FullName} is in use and no longer exists.");
                replacements[old] = (Behaviour)Activator.CreateInstance(type)!;
            }
            foreach (var (old, fresh) in replacements) StateTransfer.Copy(old, fresh, replacements);
        }
        catch (Exception e)
        {
            Log.Error($"C# reload was cancelled, keeping the previous version. {(e.InnerException ?? e).Message}");
            next.Unload();
            return false;
        }

        foreach (var id in Instances.Keys.ToArray()) Instances[id] = replacements[Instances[id]];
        foreach (var list in ByEntity.Values)
            for (var i = 0; i < list.Count; i++) list[i] = replacements[list[i]];

        var previous = _scripts;
        _scripts = next;
        foreach (var old in replacements.Keys) old.InstanceId = 0;
        previous?.Unload();
        foreach (var fresh in replacements.Values) Run(fresh, fresh.OnReloaded);
        Log.Info($"C# scripts loaded: {next.Types.Count} types, {replacements.Count} live instances kept.");
        return true;
    }

    // ---- Instances -----------------------------------------------------------------------

    internal static ulong Create(Entity entity, string typeName, string? json)
    {
        var type = _scripts?.Find(typeName);
        if (type is null)
        {
            Log.Error($"C# script type '{typeName}' was not found.");
            return 0;
        }

        var behaviour = (Behaviour)Activator.CreateInstance(type)!;
        behaviour.Entity = entity;
        behaviour.InstanceId = _nextId++;
        if (!string.IsNullOrEmpty(json))
        {
            var values = JsonSerializer.Deserialize<Dictionary<string, string>>(json) ?? [];
            foreach (var (name, value) in values) Assign(behaviour, name, value);
        }

        Instances.Add(behaviour.InstanceId, behaviour);
        if (!ByEntity.TryGetValue(entity, out var list)) ByEntity[entity] = list = [];
        list.Add(behaviour);
        var id = behaviour.InstanceId;
        Run(behaviour, behaviour.OnAwake);
        if (behaviour.IsAlive) SetEnabled(id, true);
        return id;
    }

    internal static void Destroy(ulong id)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return;
        SetEnabled(id, false);
        Instances.Remove(id);
        if (ByEntity.TryGetValue(behaviour.Entity, out var list))
        {
            list.Remove(behaviour);
            if (list.Count == 0) ByEntity.Remove(behaviour.Entity);
        }
        Run(behaviour, behaviour.OnDestroy);
        behaviour.InstanceId = 0;
    }

    internal static bool SetEnabled(ulong id, bool enabled)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return false;
        if (behaviour.Active == enabled) return true;
        behaviour.Active = enabled;
        if (enabled) behaviour.Faulted = false;
        Run(behaviour, enabled ? behaviour.OnEnabled : behaviour.OnDisabled);
        return true;
    }

    internal static bool SetProperty(ulong id, string name, string value) =>
        Instances.TryGetValue(id, out var behaviour) && Assign(behaviour, name, value);

    internal static string? GetProperty(ulong id, string name) =>
        Instances.TryGetValue(id, out var behaviour) && ExposedMember.Find(behaviour.GetType(), name) is { } member
            ? PropertyText.Format(member.Get(behaviour))
            : null;

    private static bool Assign(Behaviour behaviour, string name, string value)
    {
        if (ExposedMember.Find(behaviour.GetType(), name) is not { } member)
        {
            Log.Warning($"{behaviour.GetType().Name} has no exposed property '{name}'.");
            return false;
        }
        try
        {
            member.Set(behaviour, PropertyText.Parse(member.Type, value));
            return true;
        }
        catch (Exception e)
        {
            Log.Error($"{behaviour.GetType().Name}.{name} = '{value}' failed: {(e.InnerException ?? e).Message}");
            return false;
        }
    }

    internal static string DescribeTypes()
    {
        var types = _scripts?.Types.Values.OrderBy(t => t.FullName, StringComparer.Ordinal).Select(type => new
        {
            name = type.FullName,
            properties = ExposedMember.All(type).Select(m => new { name = m.Name, type = m.Type.Name }).ToArray(),
        });
        return JsonSerializer.Serialize(types?.ToArray() ?? []);
    }

    // ---- Frame ---------------------------------------------------------------------------

    internal static void Tick(double now, float delta)
    {
        if (_source?.TakeRebuilt() is { } image) Apply(image);
        (Now, Delta) = (now, delta);
        BeforeUpdate?.Invoke(now, delta);
        Step(behaviour => behaviour.OnUpdate);
    }

    internal static void FixedTick(float delta)
    {
        var frameDelta = Delta;
        Delta = delta;
        BeforeUpdate?.Invoke(Now, delta);
        Step(behaviour => behaviour.OnFixedUpdate);
        Delta = frameDelta;
        BeforeUpdate?.Invoke(Now, frameDelta);
    }

    private static void Step(Func<Behaviour, Action> callback)
    {
        // Scripts may create or destroy others while this runs, so walk a snapshot.
        foreach (var behaviour in Instances.Values.ToArray())
        {
            if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            if (!behaviour.Started)
            {
                behaviour.Started = true;
                Run(behaviour, behaviour.OnStart);
                if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            }
            Run(behaviour, callback(behaviour));
        }
    }

    /// <summary>A script that throws is paused, so one bad script cannot flood the log or stop the rest.</summary>
    private static void Run(Behaviour behaviour, Action callback)
    {
        try { callback(); }
        catch (Exception e)
        {
            behaviour.Faulted = true;
            Log.Error($"{behaviour.GetType().Name} on '{behaviour.Entity.Name}' was paused after an error in {callback.Method.Name}: {e}");
        }
    }

    internal static void Shutdown()
    {
        foreach (var id in Instances.Keys.Reverse().ToArray()) Destroy(id);
        _source = null;
        _scripts?.Unload();
        _scripts = null;
        BeforeUpdate = null;
        Engine.Detach();
    }
}

/// <summary>One loaded version of the game's scripts, in a context that can be unloaded.</summary>
internal sealed class ScriptAssembly
{
    private readonly Context _context = new();
    public IReadOnlyDictionary<string, Type> Types { get; }

    public ScriptAssembly(ScriptImage image)
    {
        // Loading from memory leaves the file free for the next build.
        using var code = new MemoryStream(image.Code);
        using var symbols = image.Symbols is null ? null : new MemoryStream(image.Symbols);
        _context.Directory = image.Directory;
        var assembly = _context.LoadFromStream(code, symbols);
        Types = assembly.GetTypes()
            .Where(t => !t.IsAbstract && !t.ContainsGenericParameters && typeof(Behaviour).IsAssignableFrom(t))
            .ToDictionary(t => t.FullName!);
    }

    public Type? Find(string name) =>
        Types.GetValueOrDefault(name) ?? Types.Values.FirstOrDefault(t => t.Name == name);

    [MethodImpl(MethodImplOptions.NoInlining)]
    public void Unload() => _context.Unload();

    private sealed class Context() : AssemblyLoadContext("OpenCry scripts", isCollectible: true)
    {
        public string? Directory;

        protected override Assembly? Load(AssemblyName name)
        {
            // Engine-side assemblies must be shared, or a script's base class would be a different type.
            var shared = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
            if (File.Exists(shared)) return GetLoadContext(typeof(ScriptRuntime).Assembly)!.LoadFromAssemblyName(name);
            var local = Directory is null ? null : Path.Combine(Directory, name.Name + ".dll");
            if (!File.Exists(local)) return null;
            using var stream = new MemoryStream(File.ReadAllBytes(local));
            return LoadFromStream(stream);
        }
    }
}
'''

FILES['Managed/OpenCry.Managed/ScriptSource.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Emit;
using Microsoft.CodeAnalysis.Text;
using System.Text;

namespace OpenCry;

internal sealed record ScriptImage(byte[] Code, byte[]? Symbols, string? Directory);

/// <summary>A compiled script assembly, or a directory of .cs files that is rebuilt when it changes.</summary>
internal sealed class ScriptSource(string path)
{
    private const int PollMilliseconds = 500;
    private const string DefaultUsings =
        "global using System; global using System.Collections.Generic; global using System.Linq; global using OpenCry;";

    // The alias settles the one short name that both layers could provide.
    private const string SandboxUsings = " global using Sandbox; global using Log = OpenCry.Log;";

    private static int _builds;
    private readonly string _path = Path.GetFullPath(path);
    private string _stamp = "";
    private long _nextPoll;
    private Task<ScriptImage?>? _build;

    /// <summary>Builds now, on the calling thread.</summary>
    public ScriptImage? Build()
    {
        _stamp = Stamp();
        return Read();
    }

    /// <summary>Returns a new build once, when files changed and compiled. Never blocks the frame.</summary>
    public ScriptImage? TakeRebuilt()
    {
        if (_build is { IsCompleted: true })
        {
            var finished = _build;
            _build = null;
            if (finished.Exception is { } error) Log.Error($"C# rebuild failed: {error.InnerException?.Message}");
            return finished.IsCompletedSuccessfully ? finished.Result : null;
        }
        if (_build is not null || Environment.TickCount64 < _nextPoll) return null;
        _nextPoll = Environment.TickCount64 + PollMilliseconds;
        var stamp = Stamp();
        if (stamp == _stamp) return null;
        _stamp = stamp;
        _build = Task.Run(() => Read(collectOnly: true));
        return null;
    }

    private IEnumerable<string> Files() => Directory.Exists(_path)
        ? Directory.EnumerateFiles(_path, "*.cs", SearchOption.AllDirectories)
            .Where(f => !Path.GetRelativePath(_path, f).Split(Path.DirectorySeparatorChar).Any(p => p is "bin" or "obj"))
            .Order(StringComparer.Ordinal)
        : File.Exists(_path) ? [_path] : [];

    private string Stamp() => string.Join('|', Files().Select(f => $"{f}:{File.GetLastWriteTimeUtc(f).Ticks}:{new FileInfo(f).Length}"));

    private ScriptImage? Read(bool collectOnly = false)
    {
        if (!Directory.Exists(_path))
        {
            if (!File.Exists(_path)) { Log.Error($"C# scripts were not found at {_path}"); return null; }
            var symbols = Path.ChangeExtension(_path, ".pdb");
            return new ScriptImage(File.ReadAllBytes(_path), File.Exists(symbols) ? File.ReadAllBytes(symbols) : null, Path.GetDirectoryName(_path));
        }

        var options = new CSharpParseOptions(LanguageVersion.Preview);
        var sandbox = File.Exists(Path.Combine(ScriptRuntime.RuntimeDirectory, "OpenCry.Sandbox.dll"));
        var usings = sandbox ? DefaultUsings + SandboxUsings : DefaultUsings;
        var trees = Files()
            .Select(f => CSharpSyntaxTree.ParseText(SourceText.From(File.ReadAllText(f), Encoding.UTF8), options, f))
            .Append(CSharpSyntaxTree.ParseText(SourceText.From(usings, Encoding.UTF8), options, "GlobalUsings.cs"));

        var platform = ((string?)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") ?? "").Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries);
        var known = platform.Select(Path.GetFileName).ToHashSet();
        var beside = Directory.EnumerateFiles(ScriptRuntime.RuntimeDirectory, "*.dll").Where(f => !known.Contains(Path.GetFileName(f)));

        var compilation = CSharpCompilation.Create($"Scripts.{Interlocked.Increment(ref _builds)}", trees,
            platform.Concat(beside).Where(IsManaged).Select(f => MetadataReference.CreateFromFile(f)),
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Debug));

        using var code = new MemoryStream();
        using var pdb = new MemoryStream();
        var result = compilation.Emit(code, pdb, options: new EmitOptions(debugInformationFormat: DebugInformationFormat.PortablePdb));
        if (result.Success) return new ScriptImage(code.ToArray(), pdb.ToArray(), null);

        var errors = string.Join('\\n', result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).Take(20));
        if (collectOnly) throw new InvalidOperationException(errors); // reported on the main thread
        Log.Error($"C# scripts did not compile:\\n{errors}");
        return null;
    }

    private static bool IsManaged(string file)
    {
        try { System.Reflection.AssemblyName.GetAssemblyName(file); return true; }
        catch (BadImageFormatException) { return false; }
    }
}
'''

FILES['Managed/OpenCry.Managed/StateTransfer.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;

namespace OpenCry;

/// <summary>
/// Moves the state of a live script onto a new version of its class. Fields are matched by declaring
/// class, name and type. A value that belongs to the old code (its types or delegates) is dropped,
/// because keeping it would run old code and stop the old assembly from unloading.
/// </summary>
internal static class StateTransfer
{
    private const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;

    public static void Copy(Behaviour old, Behaviour fresh, IReadOnlyDictionary<Behaviour, Behaviour> replacements)
    {
        for (var target = fresh.GetType(); target is not null && target != typeof(object); target = target.BaseType)
        {
            var source = old.GetType();
            while (source is not null && source.FullName != target.FullName) source = source.BaseType;
            if (source is null) continue;

            foreach (var field in target.GetFields(Flags))
            {
                if (source.GetField(field.Name, Flags) is not { } from) continue;
                var value = from.GetValue(old);
                if (value is Behaviour other)
                {
                    if (!replacements.TryGetValue(other, out var mapped)) continue;
                    value = mapped;
                }
                else if (value is Enum && value.GetType().IsCollectible && field.FieldType.IsEnum)
                {
                    if (value.GetType().FullName != field.FieldType.FullName || !Enum.TryParse(field.FieldType, value.ToString(), out value)) continue;
                }
                else if (value is Delegate || value is not null && HoldsOldCode(value))
                {
                    continue;
                }
                if (value is null ? !field.FieldType.IsValueType : field.FieldType.IsInstanceOfType(value)) field.SetValue(fresh, value);
            }
        }
    }

    private static bool HoldsOldCode(object value)
    {
        if (value.GetType().IsCollectible) return true;
        // A collection typed as object or an interface can still contain old instances.
        return value is System.Collections.IEnumerable items and not string && !IsPlain(value.GetType())
            && items.Cast<object?>().Any(item => item is Behaviour or Delegate || item is not null && item.GetType().IsCollectible);
    }

    private static bool IsPlain(Type type) => type.IsArray && type.GetElementType()!.IsPrimitive;
}
'''

FILES['Managed/OpenCry.Sandbox/Component.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// An independent, small implementation of the component style that s&box scripts are written in,
// backed by O3DE entities. It covers lifecycle, transforms, lookup, traces, input and rigid body
// velocity. It is not the s&box scene system: networking, prefabs and rendering calls are absent.
using OpenCry;

namespace Sandbox;

/// <summary>An O3DE entity seen from s&amp;box style code. Positions are in inches, X forward.</summary>
public sealed record GameObject(Entity Entity) : IValid
{
    public bool IsValid => Entity.IsValid;
    public string Name => Entity.Name;
    public GameObject Parent => new(Entity.Parent);

    public Transform WorldTransform
    {
        get => Units.FromO3de(Entity.Transform);
        set => Entity.SetTransform(Units.ToO3de(value));
    }

    public Vector3 WorldPosition
    {
        get => WorldTransform.Position;
        set => WorldTransform = WorldTransform with { Position = value };
    }

    public Rotation WorldRotation
    {
        get => WorldTransform.Rotation;
        set => WorldTransform = WorldTransform with { Rotation = value };
    }

    public Vector3 WorldScale
    {
        get => WorldTransform.Scale;
        set => WorldTransform = WorldTransform with { Scale = value };
    }

    public Transform LocalTransform
    {
        get => Parent is { IsValid: true } parent ? parent.WorldTransform.ToLocal(WorldTransform) : WorldTransform;
        set => WorldTransform = Parent is { IsValid: true } parent ? parent.WorldTransform.ToWorld(value) : value;
    }

    public Vector3 LocalPosition
    {
        get => LocalTransform.Position;
        set => LocalTransform = LocalTransform with { Position = value };
    }

    public Rotation LocalRotation
    {
        get => LocalTransform.Rotation;
        set => LocalTransform = LocalTransform with { Rotation = value };
    }

    public T? GetComponent<T>() where T : class => Entity.GetBehaviour<T>();
    public IEnumerable<T> GetComponents<T>() where T : class => Entity.GetBehaviours<T>();

    public static GameObject Find(string name) => new(Entity.Find(name));
}

/// <summary>Base class for s&amp;box style scripts. Mark editable members with [Property].</summary>
public abstract class Component : Behaviour, IValid
{
    static Component()
    {
        ScriptRuntime.BeforeUpdate += (now, delta) => (Time.NowDouble, Time.Now, Time.Delta) = (now, (float)now, delta);
        PropertyText.Register(Vector3.Parse, v => PropertyText.Join(v.x, v.y, v.z));
        PropertyText.Register(Vector2.Parse, v => PropertyText.Join(v.x, v.y));
        PropertyText.Register(Rotation.Parse, r => PropertyText.Join(r.x, r.y, r.z, r.w));
        PropertyText.Register(Angles.Parse, a => PropertyText.Join(a.pitch, a.yaw, a.roll));
        PropertyText.Register(text => Color.Parse(text) ?? throw new FormatException($"'{text}' is not a colour."),
            c => PropertyText.Join(c.r, c.g, c.b, c.a));
        PropertyText.Register(text => new GameObject(new Entity(ulong.Parse(text))), o => o.Entity.Id.ToString());
    }

    public GameObject GameObject => new(Entity);
    public bool IsValid => IsAlive && Entity.IsValid;

    public Transform WorldTransform { get => GameObject.WorldTransform; set => Entity.SetTransform(Units.ToO3de(value)); }
    public Vector3 WorldPosition { get => GameObject.WorldPosition; set => WorldTransform = WorldTransform with { Position = value }; }
    public Rotation WorldRotation { get => GameObject.WorldRotation; set => WorldTransform = WorldTransform with { Rotation = value }; }
    public Vector3 WorldScale { get => GameObject.WorldScale; set => WorldTransform = WorldTransform with { Scale = value }; }

    public Transform LocalTransform { get => GameObject.LocalTransform; set => GameObject.LocalTransform = value; }
    public Vector3 LocalPosition { get => LocalTransform.Position; set => LocalTransform = LocalTransform with { Position = value }; }
    public Rotation LocalRotation { get => LocalTransform.Rotation; set => LocalTransform = LocalTransform with { Rotation = value }; }

    /// <summary>Rigid body velocity in inches per second. Zero without a rigid body.</summary>
    public Vector3 Velocity { get => Units.FromO3de(Entity.Velocity); set => Entity.SetVelocity(Units.ToO3de(value)); }

    public T? GetComponent<T>() where T : class => Entity.GetBehaviour<T>();

    /// <summary>First surface between two points, ignoring this object.</summary>
    protected TraceHit? Trace(Vector3 from, Vector3 to)
    {
        var path = Units.ToO3de(to - from);
        return Engine.Raycast(Units.ToO3de(from), path, path.Length(), Entity) is { } hit
            ? new TraceHit(new GameObject(hit.Entity), Units.FromO3de(hit.Position), Units.DirectionFromO3de(hit.Normal), hit.Distance / Units.MetresPerInch)
            : null;
    }
}

public readonly record struct TraceHit(GameObject GameObject, Vector3 Position, Vector3 Normal, float Distance);

/// <summary>Input by action name, mapped onto O3DE input channels.</summary>
public static class Input
{
    private static readonly Dictionary<string, string> Actions = new(StringComparer.OrdinalIgnoreCase)
    {
        ["forward"] = "keyboard_key_alphanumeric_W",
        ["backward"] = "keyboard_key_alphanumeric_S",
        ["left"] = "keyboard_key_alphanumeric_A",
        ["right"] = "keyboard_key_alphanumeric_D",
        ["use"] = "keyboard_key_alphanumeric_E",
        ["jump"] = "keyboard_key_edit_space",
        ["run"] = "keyboard_key_modifier_shift_l",
        ["duck"] = "keyboard_key_modifier_ctrl_l",
        ["attack1"] = "mouse_button_left",
        ["attack2"] = "mouse_button_right",
    };

    public static void Bind(string action, string channel) => Actions[action] = channel;

    public static bool Down(string action) => Engine.GetInput(Actions.GetValueOrDefault(action, action)) > 0.5f;

    /// <summary>Movement from the four direction actions: X forward, Y left.</summary>
    public static Vector3 AnalogMove => new(Axis("forward", "backward"), Axis("left", "right"), 0);

    private static float Axis(string positive, string negative) => (Down(positive) ? 1 : 0) - (Down(negative) ? 1 : 0);
}
'''

FILES['Managed/OpenCry.Sandbox/OpenCry.Sandbox.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <!-- Needs the libraries that Scripts/import_sbox.py fetches and builds. -->
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <RootNamespace>Sandbox</RootNamespace>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
    <CopyLocalLockFileAssemblies>true</CopyLocalLockFileAssemblies>
    <SboxEngine>$(MSBuildThisFileDirectory)../../External/sbox/engine</SboxEngine>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../OpenCry.Managed/OpenCry.Managed.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.System/Sandbox.System.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.Layout/Sandbox.Layout.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.Navigation/Sandbox.Navigation.csproj" />
  </ItemGroup>
</Project>
'''

FILES['Managed/OpenCry.Sandbox/Units.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using OpenCry;

namespace Sandbox;

/// <summary>
/// The only place where the two coordinate systems meet. Both are right-handed with Z up.
/// s&amp;box uses inches with X forward and Y left. O3DE uses metres with Y forward and X right.
/// </summary>
public static class Units
{
    public const float MetresPerInch = 0.0254f;

    public static System.Numerics.Vector3 DirectionToO3de(Vector3 v) => new(-v.y, v.x, v.z);
    public static Vector3 DirectionFromO3de(System.Numerics.Vector3 v) => new(v.Y, -v.X, v.Z);

    public static System.Numerics.Vector3 ToO3de(Vector3 v) => DirectionToO3de(v) * MetresPerInch;
    public static Vector3 FromO3de(System.Numerics.Vector3 v) => DirectionFromO3de(v / MetresPerInch);

    // The axis swap is itself a rotation, so a quaternion's axis moves like any direction.
    public static System.Numerics.Quaternion ToO3de(Rotation r) => new(-r.y, r.x, r.z, r.w);
    public static Rotation FromO3de(System.Numerics.Quaternion q) => new(q.Y, -q.X, q.Z, q.W);

    public static Transform FromO3de(in NativeTransform t) => new(FromO3de(t.Position), FromO3de(t.Rotation), t.Scale);

    public static NativeTransform ToO3de(in Transform t) => new()
    {
        Position = ToO3de(t.Position),
        Rotation = ToO3de(t.Rotation),
        // O3DE has one scale per entity. A non-uniform scale becomes its average.
        Scale = (t.Scale.x + t.Scale.y + t.Scale.z) / 3f,
    };
}
'''

FILES['Managed/OpenGraph.Metadata/Metadata.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// Open metadata contracts that let the MIT-licensed s&box sources compile without the
// closed "Facepunch.ActionGraphs" package.
//
// This file was written from the names the public MIT sources refer to. Nothing in it comes
// from the closed package. It carries metadata only: there is no graph compiler or runtime
// here, so visual graphs do not run. In O3DE, Script Canvas is the visual language.
//
// The namespace has to match the "using" lines in the imported sources.
namespace Facepunch.ActionGraphs;

/// <summary>Marks a method without side effects.</summary>
public interface IPureAttribute;

/// <summary>Marks a method with side effects.</summary>
public interface IImpureAttribute;

/// <summary>Marks the parameter that receives the object a graph runs on.</summary>
public interface ITargetAttribute;

/// <summary>Marks a parameter edited in an inspector and never wired as an input.</summary>
public interface IPropertyAttribute;

/// <summary>Marks types whose instances are always serialized separately.</summary>
public interface IExposeWhenCachedAttribute;

/// <summary>Describes a method that can be shown as a node.</summary>
public interface INodeAttribute
{
    string Identifier { get; }
    bool DefaultInputSignal => true;
    bool DefaultOutputSignal => true;
    bool InheritAsync => false;
}

// Display metadata.
public interface ITitleAttribute { string Value { get; } }
public interface IDescriptionAttribute { string Value { get; } }
public interface IGroupAttribute { string Value { get; } }
public interface IIconAttribute { string Value { get; } }

/// <summary>Base for the obsolete node attributes that still appear in the sources.</summary>
[AttributeUsage(AttributeTargets.Method)]
public class NodeAttribute(string identifier) : Attribute, INodeAttribute
{
    public string Identifier { get; } = identifier;
}

/// <summary>Placeholder: type exposure tables name this enum. No values are consumed.</summary>
public enum AssignmentKind { Assign }

/// <summary>Names a parameter type that accepts one of several alternatives.</summary>
public abstract class Either
{
    private protected Either() { }

    public static bool IsEitherType(Type type) => type != typeof(Either) && typeof(Either).IsAssignableFrom(type);

    /// <summary>Lists the alternatives, flattening nested ones.</summary>
    public static IReadOnlyList<Type> Unwrap(Type type) =>
        IsEitherType(type) ? [.. type.GetGenericArguments().SelectMany(Unwrap)] : [type];
}

public sealed class Either<T1, T2> : Either;
'''

FILES['Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <AssemblyName>OpenGraph.Metadata</AssemblyName>
    <RootNamespace>Facepunch.ActionGraphs</RootNamespace>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
</Project>
'''

FILES['README.md'] = '''
# OpenCryBridge

C# scripting with hot reload for Open 3D Engine, joined to the MIT-licensed s&box libraries.
O3DE owns the world. CryCommon, the CryEngine-derived layer that ships in O3DE, handles logging,
console commands and variables. Source 2, CryEngine itself and closed packages are not used.

## Install

You need O3DE, Python 3, Git, and the .NET 10 SDK or newer.

```bash
cp -r OpenCryBridge ~/o3de/Gems/          # or keep it anywhere
cd ~/o3de/Gems/OpenCryBridge
python3 Scripts/setup.py --engine ~/o3de --project ~/MyGame
```

Rebuild your project. In the Editor, add **C# Script** to an entity and set **Class** to `Door` or
`Spinner`. Scripts live in `<project>/Scripts/CSharp`. Save one while the game runs and it reloads,
keeping its state. If it does not compile, the old version keeps running and the error is logged.

```csharp
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;
    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
```

Only want C#? `setup.py --without-sbox` fetches nothing from s&box. Scripts then derive from
`Behaviour`, mark members `[Exposed]`, and use O3DE units directly.

**Scripts are trusted code.** They run with the full rights of the game. Do not load scripts from
people you do not trust.

## What is inside

| Part | Where | State |
|---|---|---|
| C interface between engine and C# | `Code/Include/OpenCryBridge/BridgeAbi.h` | works |
| .NET host, no link-time dependency | `Code/Source/Host` | works |
| Logging, console, variables through CryCommon | `Code/Source/Cry` | compiled against O3DE headers |
| O3DE system component and C# Script component | `Code/Source/Clients` | compiled against O3DE headers |
| Lifecycle, properties, Roslyn builds, hot reload | `Managed/OpenCry.Managed` | works |
| s&box style `Component` and `GameObject`, unit conversion | `Managed/OpenCry.Sandbox` | works |
| Open stand-in for the closed ActionGraphs metadata | `Managed/OpenGraph.Metadata` | works; graphs do not run |
| s&box importer, pinned commit | `Scripts/import_sbox.py` | works |
| s&box scene and prefab converter | `Scripts/convert_scene.py` | works; not yet opened in the Editor |
| Header catalog, detection and installer | `Headers`, `Code/Include/OpenHeaders` | works |

"Works" means covered by the tests in `Tests`, which run the real .NET runtime against a small fake
world. **The Gem has not been built or run inside a full O3DE build yet.**

### s&box libraries

These 15 build without Source 2 and without ActionGraphs: System, Bind, Filesystem, Reflection,
Hotload, Layout, Navigation, Mounting, Projects, CodeUpgrader, Generator, Razor, Compiling,
Services.Public, and the Razor component contracts. System, Layout and Navigation can be used from
scripts now. The others are built and ready to connect.

`Sandbox.Reflection` is built without `NodeLibrary.cs`, the adapter for the closed graph runtime.
`Sandbox.Compiling` and `Sandbox.System` reference the MIT-licensed Sentry package. Nothing in this
Gem starts it, so no reports are sent.

### Not done

`Sandbox.Engine`, the editor, UI rendering and Borealis call the native Source 2 engine in hundreds of
files. Each call needs an O3DE replacement. Suggested order:

1. Build and run this Gem in O3DE. Fix what that shows.
2. Inspector: list classes and typed properties using `DescribeScripts`.
3. UI: `Sandbox.UI` on `Sandbox.Layout`, drawn by an Atom pass.
4. Audio, animation, and spawning prefabs from C#.
5. Networked properties over the Multiplayer Gem.
6. Borealis as an optional renderer.

## Header library

`Headers/catalog.txt` lists every header you may look for, with its real name, license and package.

```c
#include <OpenHeaders/StandardC.h>  /* all of ISO C */
#include <OpenHeaders/Posix.h>      /* all Unix headers present */
#include <OpenHeaders/WindowsApi.h> /* Windows headers, in a working order */
#include <OpenHeaders/Detect.h>
#if OPENHEADERS_HAS_PNG_H
#include <png.h>
#endif
```

```bash
python3 Scripts/install_headers.py --list
python3 Scripts/install_headers.py --all --apt --run   # Ubuntu and Debian
python3 Scripts/install_headers.py png.h --vcpkg       # any platform
```

Libraries come from package managers because a header is useless without its matching library. GPL
libraries are skipped unless you ask, since linking them affects the license of your game. Closed SDKs
are detected but never fetched. Names that are programs or protocols, such as Tor or IPFS, have a note
on how to reach them. License and package columns are a guide: check them before you ship.

## Tests

```bash
python3 Scripts/setup.py
cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure
```

## License

Apache-2.0 or MIT, like O3DE. See `LICENSE.txt`.
'''

FILES['Registry/opencrybridge.setreg'] = '''
{
    "O3DE": {
        "OpenCryBridge": {
            "RuntimeDirectory": "@gemroot:OpenCryBridge@/Managed/bin/runtime",
            "ScriptPath": "@projectroot@/Scripts/CSharp"
        }
    }
}
'''

FILES['Samples/Scripts/Door.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Copy this folder to <project>/Scripts/CSharp. Edit it while the game runs to see it reload.

/// <summary>Swings open around its own Z axis when the player presses "use" nearby.</summary>
public sealed class Door : Component
{
    [Property] public float OpenAngle { get; set; } = 90f;
    [Property] public float DegreesPerSecond { get; set; } = 120f;
    [Property] public float ReachInches { get; set; } = 100f;
    [Property] public string PlayerName { get; set; } = "Player";

    private Rotation _closed;
    private float _angle;
    private bool _open;
    private bool _wasPressed;

    protected override void OnStart() => _closed = LocalRotation;

    protected override void OnUpdate()
    {
        var pressed = Input.Down("use");
        if (pressed && !_wasPressed && PlayerIsNear()) _open = !_open;
        _wasPressed = pressed;

        var target = _open ? OpenAngle : 0f;
        if (_angle == target) return;
        var step = DegreesPerSecond * Time.Delta;
        _angle = Math.Abs(target - _angle) <= step ? target : _angle + Math.Sign(target - _angle) * step;
        LocalRotation = _closed * Rotation.FromYaw(_angle);
    }

    private bool PlayerIsNear()
    {
        var player = GameObject.Find(PlayerName);
        return player.IsValid && player.WorldPosition.Distance(WorldPosition) <= ReachInches;
    }
}
'''

FILES['Samples/Scripts/Spinner.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT

/// <summary>Turns at a steady rate.</summary>
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;

    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
'''

FILES['Scripts/convert_scene.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Convert an s&box .scene or .prefab source file into an O3DE .prefab.

    python3 Scripts/convert_scene.py start.scene Start.prefab

Kept: the object tree, names, transforms, and your own C# components with their simple values.
Built-in s&box components have no direct match here. They are listed in <output>.report.json with
their original data, so nothing is lost silently. Only convert content that you may use.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

INCH = 0.0254
TRANSFORM = "{27F1E1A1-8D9D-4C3B-BD3A-AFB9762449C0} TransformComponent"
EDITOR_COMPONENTS = (
    "EditorDisabledCompositionComponent", "EditorEntityIconComponent", "EditorEntitySortComponent",
    "EditorInspectorComponent", "EditorLockComponent", "EditorOnlyEntityComponent",
    "EditorPendingCompositionComponent", "EditorVisibilityComponent",
)
BOOKKEEPING = {"Flags", "OnComponentDestroy", "OnComponentDisabled", "OnComponentEnabled",
               "OnComponentFixedUpdate", "OnComponentStart", "OnComponentUpdate"}


def stable_id(*parts) -> int:
    """The same input always gives the same 63-bit id, so converting twice makes no spurious changes."""
    return int.from_bytes(hashlib.sha256("/".join(parts).encode()).digest()[:8], "big") >> 1 or 1


def floats(text, default):
    values = [float(v) for v in text.split(",")] if isinstance(text, str) and text else list(default)
    return values if len(values) == len(default) and all(map(math.isfinite, values)) else list(default)


def position(v):
    """Inches, X forward, Y left -> metres, Y forward, X right."""
    return [-v[1] * INCH, v[0] * INCH, v[2] * INCH]


def euler_degrees(q):
    """Quaternion (already in O3DE axes) to the X, Y, Z degrees O3DE stores: R = Rx * Ry * Rz."""
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    sin_y = max(-1.0, min(1.0, 2 * (x * z + w * y)))
    if abs(sin_y) > 0.999999:  # looking straight along X: only the sum of the other two is defined
        return [math.degrees(math.atan2(2 * (y * z + w * x), 1 - 2 * (x * x + z * z))), math.copysign(90.0, sin_y), 0.0]
    return [
        math.degrees(math.atan2(2 * (w * x - y * z), 1 - 2 * (x * x + y * y))),
        math.degrees(math.asin(sin_y)),
        math.degrees(math.atan2(2 * (w * z - x * y), 1 - 2 * (y * y + z * z))),
    ]


class Converter:
    def __init__(self, script_type: str):
        self.script_type = script_type
        self.entities = {}
        self.unmapped = []

    @staticmethod
    def entity_key(guid):
        return f"Entity_[{stable_id('entity', guid)}]"

    def components(self, key, parent, transform=None, children=()):
        result = {}

        def add(type_name, **fields):
            number = stable_id(key, type_name, str(len(result)))
            result[f"Component_[{number}]"] = {"$type": type_name, "Id": number, **fields}

        for name in EDITOR_COMPONENTS:
            add(name, **({"Child Entity Order": list(children)} if name == "EditorEntitySortComponent" and children else {}))
        add(TRANSFORM, **{"Parent Entity": parent}, **({"Transform Data": transform} if transform else {}))
        return result, add

    def convert(self, obj, parent, path):
        name = obj.get("Name") or "Object"
        path = f"{path}/{name}"
        guid = obj.get("__guid") or path
        key = self.entity_key(guid)
        if key in self.entities:
            key = self.entity_key(f"{guid}#{len(self.entities)}")

        rotation = floats(obj.get("Rotation"), (0, 0, 0, 1))
        scale = floats(obj.get("Scale"), (1, 1, 1))
        transform = {
            "Translate": position(floats(obj.get("Position"), (0, 0, 0))),
            "Rotate": euler_degrees([-rotation[1], rotation[0], rotation[2], rotation[3]]),
            "UniformScale": sum(scale) / 3,
        }
        if max(scale) - min(scale) > 1e-4:
            self.note(path, "non-uniform scale averaged", scale)
        if obj.get("__Prefab"):
            self.note(path, "nested prefab instance", obj["__Prefab"])
        if obj.get("Enabled") is False:
            self.note(path, "object was disabled", None)

        self.entities[key] = None  # keep parents ahead of children
        children = [self.convert(child, key, path) for child in obj.get("Children") or []]
        components, add = self.components(key, parent, transform, children)
        for component in obj.get("Components") or []:
            kind = component.get("__type", "")
            if not kind or kind.startswith(("Sandbox.", "Editor.")):
                self.note(path, f"component {kind or 'without a type'}", component)
                continue
            values = {}
            for field, value in component.items():
                if field.startswith("__") or field in BOOKKEEPING or value is None:
                    continue
                if isinstance(value, (str, int, float, bool)):
                    values[field] = str(value).lower() if isinstance(value, bool) else str(value)
                else:
                    self.note(path, f"{kind}.{field}", value)
            # The Editor stores runtime-only components inside this wrapper.
            add("GenericComponentWrapper", m_template={"$type": self.script_type, "Class": kind, "Properties": values})
        self.entities[key] = {"Id": key, "Name": name, "Components": components}
        return key

    def note(self, path, what, data):
        self.unmapped.append({"object": path, "what": what, "data": data})


def script_type() -> str:
    text = (Path(__file__).resolve().parent.parent / "Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h").read_text()
    return text.split('CSharpScriptComponentTypeId = "')[1].split('"')[0] + " CSharpScriptComponent"


def convert(data: dict, name: str):
    roots = data["GameObjects"] or [] if "GameObjects" in data else [data["RootObject"]] if "RootObject" in data else None
    if roots is None:
        raise ValueError("not an s&box scene or prefab: it has neither GameObjects nor RootObject")
    converter = Converter(script_type())
    container = f"Entity_[{stable_id('container', data.get('__guid') or name)}]"
    children = [converter.convert(root, container, "") for root in roots]
    components, add = converter.components(container, "", children=children)
    add("EditorPrefabComponent")
    prefab = {
        "ContainerEntity": {"Id": container, "Name": name, "Components": components},
        "Entities": converter.entities,
    }
    return prefab, converter.unmapped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"{args.output} already exists.")
    try:
        prefab, unmapped = convert(json.loads(args.source.read_text(encoding="utf-8-sig")), args.output.stem)
    except ValueError as error:
        sys.exit(f"{args.source}: {error}")
    args.output.write_text(json.dumps(prefab, indent=4))
    report = args.output.with_suffix(".report.json")
    report.write_text(json.dumps(unmapped, indent=2))
    print(f"{len(prefab['Entities'])} entities written. {len(unmapped)} items need attention: {report}")


if __name__ == "__main__":
    main()
'''

FILES['Scripts/generate_headers.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Turn Headers/catalog.txt into Detect.h and Catalog.inl. Run it after editing the catalog."""
import re
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
KINDS = ("std", "posix", "win", "open", "gpl", "vendor", "none")
FIELDS = ("requested", "header", "license", "vcpkg", "apt", "note")
NOTICE = "/* SPDX-License-Identifier: Apache-2.0 OR MIT */\\n/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */\\n"


def read_catalog():
    rows, kind, seen = [], None, set()
    for number, line in enumerate((GEM / "Headers" / "catalog.txt").read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            kind = line.strip("[]")
            if kind not in KINDS:
                sys.exit(f"catalog.txt:{number}: unknown section {kind}")
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) > len(FIELDS) or parts[0] in seen:
            sys.exit(f"catalog.txt:{number}: too many fields or a repeated name")
        seen.add(parts[0])
        row = dict(zip(FIELDS, parts + [""] * (len(FIELDS) - len(parts))), kind=kind)
        row["header"] = "" if row["header"] == "-" else row["header"] or row["requested"]
        rows.append(row)
    return rows


def macro(header):
    return "OPENHEADERS_HAS_" + re.sub(r"\\W", "_", header).upper()


def main():
    rows = read_catalog()
    headers = {}
    for row in rows:
        if row["header"]:
            other = headers.setdefault(macro(row["header"]), row["header"])
            if other != row["header"]:
                sys.exit(f"{other} and {row['header']} need different macro names")

    detect = [NOTICE, "/* OPENHEADERS_HAS_X is 1 when the compiler can find X, else 0. Nothing is included here. */\\n#pragma once\\n"]
    for name, header in sorted(headers.items()):
        detect.append(f"#if __has_include(<{header}>)\\n#define {name} 1\\n#else\\n#define {name} 0\\n#endif")
    (GEM / "Code/Include/OpenHeaders/Detect.h").write_text("\\n".join(detect) + "\\n")

    entries = [NOTICE]
    for row in rows:
        text = ", ".join(f'"{row[f]}"' for f in FIELDS)
        entries.append(f'{{ {text}, OPENHEADERS_KIND_{row["kind"].upper()}, {macro(row["header"]) if row["header"] else 0} }},')
    (GEM / "Code/Source/OpenHeaders/Catalog.inl").write_text("\\n".join(entries) + "\\n")
    print(f"{len(rows)} names, {len(headers)} distinct headers")


if __name__ == "__main__":
    main()
'''

FILES['Scripts/import_sbox.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Fetch the MIT-licensed s&box libraries and build them without Source 2.

The sources come from the official repository at a pinned commit and land in
External/sbox, which git ignores. Only the projects in PROJECTS are taken. Native
binaries, game content, and the closed ActionGraphs package are never fetched into
the result.

    python3 Scripts/import_sbox.py                 # clone, adapt, build
    python3 Scripts/import_sbox.py --source DIR    # use an existing checkout
    python3 Scripts/import_sbox.py --no-build
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPSTREAM = "https://github.com/Facepunch/sbox-public"
COMMIT = "2f513945c3b74b7c268329a4bbd220e1c2edd93d"
GEM = Path(__file__).resolve().parent.parent
DEST = GEM / "External" / "sbox"

# Projects that build with no native engine, and what each one gives an O3DE project.
PROJECTS = {
    "Sandbox.System": "math, time, attributes, diagnostics, utilities",
    "Sandbox.Bind": "property binding",
    "Sandbox.Filesystem": "virtual file system and file watching",
    "Sandbox.Reflection": "type library",
    "Sandbox.Hotload": "object migration between assembly versions",
    "Sandbox.Layout": "flexbox and grid layout",
    "Sandbox.Navigation": "navigation mesh, path queries, crowds",
    "Sandbox.Mounting": "content mounting interfaces",
    "Sandbox.Projects": "project file model",
    "Sandbox.CodeUpgrader": "Roslyn analyzers that migrate old API use",
    "Sandbox.Generator": "source generators",
    "Sandbox.Razor": "Razor UI compiler",
    "Sandbox.Compiling": "runtime C# compilation",
    "Sandbox.Services.Public": "service data models",
    "Microsoft.AspNetCore.Components": "Razor component contracts",
}
# Individual source folders that an allowed project compiles in from its neighbours.
SHARED_SOURCES = ["Borealis.Slang/Surfaces"]
SHARED_FILES = ["Directory.Packages.props"]

TEXT_SUFFIXES = {
    ".cs", ".csproj", ".props", ".targets", ".md", ".txt", ".json", ".razor", ".resx",
    ".editorconfig", ".shipped", ".unshipped", ".xml", ".scss",
}
CLOSED_PACKAGES = re.compile(r'^.*PackageReference Include="Facepunch\\.[^"]*".*$\\r?\\n?', re.M)
METADATA_REF = "$(OpenCryGem)/Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj"


def run(*args, cwd=None):
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def fetch(into: Path):
    run("git", "init", "-q", into)
    run("git", "remote", "add", "origin", UPSTREAM, cwd=into)
    paths = [f"/engine/{p}/" for p in PROJECTS]
    paths += [f"/engine/{p}/" for p in SHARED_SOURCES]
    paths += [f"/engine/{p}" for p in SHARED_FILES]
    paths += ["/LICENSE.md", "/game/thirdpartylegalnotices/"]
    run("git", "sparse-checkout", "set", "--no-cone", *paths, cwd=into)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT, cwd=into)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=into)


def copy_text(src: Path, dst: Path, manifest: dict, skipped: list, root: Path):
    for path in sorted(src.rglob("*")) if src.is_dir() else [src]:
        parts = path.relative_to(root).parts
        if not path.is_file() or path.is_symlink() or {"bin", "obj"} & set(parts):
            continue
        rel = "/".join(parts)
        data = path.read_bytes()
        named = path.name == ".editorconfig"
        if b"\\0" in data or not (named or path.suffix.lower() in TEXT_SUFFIXES):
            skipped.append(rel)
            continue
        target = dst / Path(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()


def adapt(engine: Path, framework: str):
    """Retarget project files and cut the closed dependency. No .cs file is edited."""
    for name in PROJECTS:
        project = engine / name / f"{name}.csproj"
        text = project.read_text(encoding="utf-8-sig")
        uses_graphs = "Facepunch.ActionGraphs" in text
        text = CLOSED_PACKAGES.sub("", text)
        text = re.sub(r"net11\\.0", framework, text)
        text = re.sub(r"<LangVersion>(latest|15)</LangVersion>", "<LangVersion>preview</LangVersion>", text)
        # Compiler warnings differ between SDK versions, so they must not stop the import.
        text = re.sub(r"<TreatWarningsAsErrors>\\s*true\\s*</TreatWarningsAsErrors>", "", text, flags=re.I)
        # The interop code generator is a separate tool; these projects do not need its output.
        text = re.sub(r'^.*<Import Project="[^"]*CodeGen\\.Targets"\\s*/>.*$\\r?\\n?', "", text, flags=re.M)
        # Keep every output inside the project folder.
        text = re.sub(r"<OutputPath>[^<]*</OutputPath>", "", text)
        extra = ""
        if uses_graphs:
            extra += f'    <ProjectReference Include="{METADATA_REF}" />\\n'
        if name == "Sandbox.Reflection":
            # The adapter for the closed graph runtime. Script Canvas fills that role here.
            extra += '    <Compile Remove="TypeLibrary/NodeLibrary.cs" />\\n'
        if extra:
            head, tail = text.rsplit("</Project>", 1)
            text = f"{head}  <ItemGroup>\\n{extra}  </ItemGroup>\\n</Project>{tail}"
        project.write_text(text, encoding="utf-8")
    (engine / "Directory.Build.props").write_text(
        "<Project>\\n  <PropertyGroup>\\n"
        "    <OpenCryGem>$([MSBuild]::NormalizeDirectory('$(MSBuildThisFileDirectory)../../..'))</OpenCryGem>\\n"
        "  </PropertyGroup>\\n</Project>\\n"
    )


def build(engine: Path) -> dict:
    solution = engine / "Imported.proj"
    refs = "".join(f'    <P Include="{n}/{n}.csproj" />\\n' for n in PROJECTS)
    solution.write_text(
        f"<Project>\\n  <ItemGroup>\\n{refs}  </ItemGroup>\\n"
        '  <Target Name="Restore"><MSBuild Projects="@(P)" Targets="Restore" /></Target>\\n'
        '  <Target Name="Build"><MSBuild Projects="@(P)" Targets="Build" BuildInParallel="true"'
        ' Properties="Configuration=Release" ContinueOnError="true" /></Target>\\n</Project>\\n'
    )
    run("dotnet", "msbuild", solution, "-t:Restore", "-v:q", "-nologo")
    result = subprocess.run(
        ["dotnet", "msbuild", str(solution), "-t:Build", "-v:q", "-nologo", "-m"],
        capture_output=True, text=True,
    )
    log = engine / "build.log"
    log.write_text(result.stdout + result.stderr)
    failed = {}
    for line in log.read_text().splitlines():
        found = re.search(r"error (\\w+): (.*?) \\[.*?([\\w.]+)\\.csproj", line)
        if found:
            failed.setdefault(found[3], f"{found[1]}: {found[2]}")
    for name in PROJECTS:
        # MSBuild skips a project silently when something it depends on failed.
        if name not in failed and not list((engine / name / "bin").rglob(f"{name}.dll")):
            failed[name] = f"no output, see {log}"
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="existing sbox-public checkout")
    parser.add_argument("--framework", default="net10.0", help="target framework (default: net10.0)")
    parser.add_argument("--no-build", action="store_true")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        source = args.source.resolve() if args.source else Path(tmp) / "sbox"
        if not args.source:
            print(f"Fetching {UPSTREAM} at {COMMIT[:12]}")
            fetch(source)
        license_text = (source / "LICENSE.md").read_text(encoding="utf-8")
        if "Permission is hereby granted, free of charge" not in license_text:
            sys.exit("LICENSE.md is not the expected MIT text. Review it before importing.")
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True).stdout.strip()

        if DEST.exists():
            if not (DEST / "IMPORT.json").exists():
                sys.exit(f"{DEST} exists and was not made by this script. Move it first.")
            shutil.rmtree(DEST)
        engine = DEST / "engine"
        manifest, skipped = {}, []
        for item in [*PROJECTS, *SHARED_SOURCES, *SHARED_FILES]:
            copy_text(source / "engine" / item, engine, manifest, skipped, source / "engine")
        shutil.copy(source / "LICENSE.md", DEST / "LICENSE.md")
        notices = source / "game" / "thirdpartylegalnotices"
        shutil.copytree(notices, DEST / "thirdpartylegalnotices")

    record = {
        "upstream": UPSTREAM, "commit": commit, "license": "MIT", "framework": args.framework,
        "projects": PROJECTS, "skipped_non_text": skipped, "original_sha256": manifest,
    }
    (DEST / "IMPORT.json").write_text(json.dumps(record, indent=1))
    adapt(engine, args.framework)
    print(f"Imported {len(manifest)} text files, skipped {len(skipped)} others")
    if args.no_build:
        return
    failed = build(engine)
    for name in PROJECTS:
        print(f"  {'FAILED' if name in failed else 'ok':7}{name}" + (f"  {failed[name]}" if name in failed else ""))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
'''

FILES['Scripts/install_headers.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Install the libraries behind the headers in Headers/catalog.txt.

    python3 Scripts/install_headers.py --list                    # what is available, and from where
    python3 Scripts/install_headers.py png.h zlib.h --apt        # print the command for these
    python3 Scripts/install_headers.py --all --apt --run         # install every permissive library (sudo)
    python3 Scripts/install_headers.py png.h --vcpkg             # print a vcpkg.json (Windows, macOS, Linux)

GPL and AGPL libraries are left out unless you add --include-gpl. Closed SDKs are never installed.
"""
import argparse
import json
import subprocess
import sys

sys.dont_write_bytecode = True
from generate_headers import read_catalog  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="header names")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--include-gpl", action="store_true")
    parser.add_argument("--apt", action="store_true")
    parser.add_argument("--vcpkg", action="store_true")
    parser.add_argument("--run", action="store_true", help="run the apt command instead of printing it")
    args = parser.parse_args()
    rows = read_catalog()

    if args.list:
        for r in rows:
            print(f"{r['kind']:7}{r['requested']:40}{r['license']:16}{r['vcpkg'] or r['apt']:24}{r['note']}")
        return
    if not (args.names or args.all) or args.apt == args.vcpkg:
        parser.error("give header names or --all, and one of --apt or --vcpkg")

    known = {name: r for r in rows for name in (r["header"], r["requested"]) if name}
    unknown = [n for n in args.names if n not in known]
    if unknown:
        sys.exit(f"Not in the catalog: {', '.join(unknown)}")
    chosen = rows if args.all else [known[n] for n in args.names]

    column, packages = "apt" if args.apt else "vcpkg", set()
    for r in chosen:
        if r["kind"] == "gpl" and not args.include_gpl:
            reason = f"{r['license']}: add --include-gpl if your project can accept that"
        elif r["kind"] not in ("open", "gpl", "posix", "none") or not r[column]:
            reason = r["note"] or ("part of the system" if r["kind"] in ("std", "posix", "win") else f"no {column} package")
        else:
            packages.add(r[column])
            continue
        if not args.all:
            print(f"skipped {r['requested']}: {reason}", file=sys.stderr)

    if args.vcpkg:
        print(json.dumps({"name": "opencrybridge-headers", "version": "0.1.0", "dependencies": sorted(packages)}, indent=2))
        return
    if not packages:
        return
    if not args.run:
        print("sudo apt-get install", *sorted(packages))
        return
    # Names differ between releases, so a missing package must not block the rest.
    have = {p for p in packages if subprocess.run(["apt-cache", "show", "--no-all-versions", p], capture_output=True).returncode == 0}
    for p in sorted(packages - have):
        print(f"not in this release: {p}", file=sys.stderr)
    subprocess.run(["sudo", "apt-get", "install", "-y", *sorted(have)], check=True)


if __name__ == "__main__":
    main()
'''

FILES['Scripts/pack_text.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Write the whole Gem as one text file that can be pasted anywhere and unpacks itself.

    python3 Scripts/pack_text.py OpenCryBridge.py
    python3 OpenCryBridge.py ~/o3de/Gems        # on the other machine
"""
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
HEAD = \'\'\'#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""OpenCryBridge for Open 3D Engine, as one text file.

Save this text as OpenCryBridge.py and run:  python3 OpenCryBridge.py <folder>
It creates <folder>/OpenCryBridge. Then read README.md in there.
"""
import sys
from pathlib import Path

FILES = {}
\'\'\'
TAIL = \'\'\'
def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser() / "OpenCryBridge"
    if root.exists():
        sys.exit(f"{root} already exists. Nothing was changed.")
    for name, text in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text[1:].encode("utf-8"))
    print(f"Wrote {len(FILES)} files to {root}")


main()
\'\'\'


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=GEM, capture_output=True, check=True).stdout
    parts = [HEAD]
    for name in sorted(n for n in listed.decode().split("\\0") if n):
        text = (GEM / name).read_bytes().decode("utf-8")
        # Readable raw text. Only the characters that would end the literal are treated specially.
        body = text.replace("\\\\", "\\\\\\\\").replace("\'\'\'", "\\\\'\\\\'\\\\'")
        if body.endswith("'"):
            body = body[:-1] + "\\\\'"
        parts.append(f"\\nFILES[{name!r}] = \'\'\'\\n{body}\'\'\'\\n")
    Path(sys.argv[1]).write_bytes(("".join(parts) + TAIL).encode("utf-8"))


if __name__ == "__main__":
    main()
'''

FILES['Scripts/setup.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Prepare the Gem: fetch the s&box libraries, build the C# side, and add the Gem to a project.

    python3 Scripts/setup.py                                   # C# with the s&box libraries
    python3 Scripts/setup.py --without-sbox                    # C# only, nothing is fetched from s&box
    python3 Scripts/setup.py --engine ~/o3de --project ~/Game  # also register and enable the Gem
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
RUNTIME = GEM / "Managed" / "bin" / "runtime"


def run(*args):
    print("+", *args)
    subprocess.run([str(a) for a in args], check=True)


def build_managed(with_sbox: bool):
    projects = ["OpenCry.Managed"] + (["OpenCry.Sandbox"] if with_sbox else [])
    shutil.rmtree(RUNTIME, ignore_errors=True)
    RUNTIME.mkdir(parents=True)
    # The later project adds files. Files from OpenCry.Managed, which owns the runtime config, win.
    for name in projects:
        run("dotnet", "build", GEM / "Managed" / name, "-c", "Release", "-v", "q", "-nologo", "-clp:ErrorsOnly")
        output = GEM / "Managed" / name / "bin" / "Release" / "net10.0"
        for item in output.rglob("*"):
            target = RUNTIME / item.relative_to(output)
            if item.is_file() and not target.exists() and (name == "OpenCry.Managed" or item.suffix in (".dll", ".pdb")):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(item, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--without-sbox", action="store_true")
    parser.add_argument("--sbox-source", type=Path, help="existing sbox-public checkout to use instead of cloning")
    parser.add_argument("--engine", type=Path, help="O3DE engine folder")
    parser.add_argument("--project", type=Path, help="O3DE project folder")
    args = parser.parse_args()

    if not shutil.which("dotnet"):
        sys.exit("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0")
    if bool(args.engine) != bool(args.project):
        parser.error("--engine and --project go together")

    if not args.without_sbox:
        source = ["--source", args.sbox_source] if args.sbox_source else []
        run(sys.executable, GEM / "Scripts" / "import_sbox.py", *source)
    build_managed(not args.without_sbox)

    if args.engine:
        cli = args.engine / "scripts" / ("o3de.bat" if os.name == "nt" else "o3de.sh")
        run(cli, "register", "--gem-path", GEM)
        run(cli, "enable-gem", "--gem-name", "OpenCryBridge", "--project-path", args.project)
        scripts = args.project / "Scripts" / "CSharp"
        if not args.without_sbox and not scripts.exists():
            shutil.copytree(GEM / "Samples" / "Scripts", scripts)
            print(f"Sample scripts are in {scripts}")
    print("Done. Build your O3DE project, then add a 'C# Script' component to an entity.")


if __name__ == "__main__":
    main()
'''

FILES['Tests/BridgeTests.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Runs the real .NET runtime against a small fake world. No O3DE needed.
// Usage: BridgeTests <runtime directory> <sample scripts directory>
#include "../Code/Source/Host/DotNetHost.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <algorithm>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using OpenCryBridge::DotNetHost;

static int g_failures = 0;
#define CHECK(condition) \\
    do { if (!(condition)) { ++g_failures; std::printf("FAIL line %d: %s\\n", __LINE__, #condition); } } while (0)

struct World
{
    struct Item { std::string name; OcbTransform transform; OcbVec3 velocity{}; OcbEntity parent = 0; };
    std::map<OcbEntity, Item> items;
    std::map<std::string, float> input;
    std::vector<std::string> errors, infos;
    int transformCalls = 0;
};
static World& W(void* context) { return *static_cast<World*>(context); }

static int32_t CopyOut(const std::string& text, char* buffer, int32_t capacity)
{
    if (buffer && capacity > 0)
    {
        const size_t count = std::min<size_t>(text.size(), capacity - 1);
        std::memcpy(buffer, text.data(), count);
        buffer[count] = 0;
    }
    return static_cast<int32_t>(text.size());
}

static OcbHostApi MakeHost(World& world)
{
    OcbHostApi api{};
    api.version = OCB_ABI_VERSION;
    api.size = sizeof(api);
    api.context = &world;
    api.log = [](void* c, int32_t level, const char* text) { (level == OCB_LOG_ERROR ? W(c).errors : W(c).infos).push_back(text); };
    api.execute_command = [](void*, const char*) { return 1; };
    api.get_cvar = [](void*, const char* name, char* b, int32_t n) { return std::string(name) == "long" ? CopyOut(std::string(1000, 'x'), b, n) : -1; };
    api.entity_exists = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.count(e)); };
    api.entity_name = [](void* c, OcbEntity e, char* b, int32_t n) { auto i = W(c).items.find(e); return i == W(c).items.end() ? -1 : CopyOut(i->second.name, b, n); };
    api.entity_find = [](void* c, const char* name) -> OcbEntity { for (auto& [id, item] : W(c).items) if (item.name == name) return id; return 0; };
    api.entity_parent = [](void* c, OcbEntity e) -> OcbEntity { auto i = W(c).items.find(e); return i == W(c).items.end() ? 0 : i->second.parent; };
    api.get_transforms = [](void* c, const OcbEntity* e, OcbTransform* out, int32_t n) {
        ++W(c).transformCalls; int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { out[k] = i->second.transform; ++done; }
        return done; };
    api.set_transforms = [](void* c, const OcbEntity* e, const OcbTransform* in, int32_t n) {
        int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { i->second.transform = in[k]; ++done; }
        return done; };
    api.raycast = [](void*, OcbVec3 s, OcbVec3 d, float distance, OcbEntity ignore, OcbRayHit* hit) {
        *hit = { ignore + 1, { s.x + d.x * 2, s.y + d.y * 2, s.z + d.z * 2 }, { -d.x, -d.y, -d.z }, 2.0f };
        return distance > 2.0f ? 1 : 0; };
    api.get_velocity = [](void* c, OcbEntity e, OcbVec3* v) { *v = W(c).items[e].velocity; return 1; };
    api.set_velocity = [](void* c, OcbEntity e, OcbVec3 v) { W(c).items[e].velocity = v; return 1; };
    api.apply_impulse = [](void*, OcbEntity, OcbVec3) { return 1; };
    api.get_input = [](void* c, const char* name) { return W(c).input[name]; };
    return api;
}

static void Write(const fs::path& file, const std::string& text) { std::ofstream(file, std::ios::binary) << text; }

static std::string Property(const OcbManagedApi& api, OcbInstance id, const char* name)
{
    char buffer[256] = "";
    return api.get_property(id, name, buffer, sizeof(buffer)) < 0 ? "<none>" : buffer;
}

static bool TickUntil(const OcbManagedApi& api, const std::function<bool()>& done)
{
    const auto limit = std::chrono::steady_clock::now() + std::chrono::seconds(20);
    while (std::chrono::steady_clock::now() < limit)
    {
        api.tick(0, 0);
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    return false;
}

static const char* ProbeV1 = R"(
public enum Mode { Slow, Fast }
public class Probe : Component
{
    [Property] public int Version { get; set; } = 1;
    [Property] public int Awakes, Starts, Updates, Fixed, Reloads, Disables;
    [Property] public Vector3 Offset { get; set; }
    [Property] public Mode Mode { get; set; }
    [Property] public string Text { get; set; } = "";
    [Property] public bool Boom { get; set; }
    [Property] public string Result { get; set; } = "";
    private Probe _friend;
    private List<Probe> _old = new();
    protected override void OnAwake() { Awakes++; _old.Add(this); }
    protected override void OnStart() { Starts++; }
    protected override void OnUpdate()
    {
        Updates++;
        _friend = GameObject.Find("Friend").GetComponent<Probe>();
        if (Boom) throw new Exception("boom");
        if (Text == "move") { WorldPosition = new Vector3(100, 0, 0); WorldRotation = Rotation.FromYaw(90); Text = ""; }
        if (Text == "trace") { var hit = Trace(0, new Vector3(1000, 0, 0)); Result = $"{hit?.Position.x:0.0} {hit?.Normal.x:0}"; Text = ""; }
        if (Text == "cvar") { Result = (OpenCry.Engine.GetCVar("long")?.Length ?? -1) + " " + (OpenCry.Engine.GetCVar("none") == null); Text = ""; }
        if (Text == "velocity") { Velocity = new Vector3(100, 0, 0); Text = ""; }
        if (Text == "destroyfriend") { Result = _friend == null ? "null" : "found"; Text = ""; }
    }
    protected override void OnFixedUpdate() { Fixed++; Result = Time.Delta.ToString("0.000"); }
    protected override void OnDisabled() { Disables++; }
    protected override void OnReloaded() { Reloads++; Result = _friend == null ? "lost" : "friend v" + _friend.Code; }
    public int Code => 1;
}
)";

static std::string Replace(std::string text, const std::string& from, const std::string& to)
{
    const size_t at = text.find(from);
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

int main(int argc, char** argv)
{
    if (argc != 3) return 2;
    World world;
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    world.items[2] = { "Friend", { {}, 0, 0, 0, 1, 1 } };

    DotNetHost missing;
    CHECK(!missing.Start("/nonexistent", MakeHost(world)));
    CHECK(!missing.Error().empty());

    OcbHostApi wrong = MakeHost(world);
    wrong.version = 99;
    DotNetHost mismatched;
    CHECK(!mismatched.Start(argv[1], wrong));
    CHECK(mismatched.Error().find("different versions") != std::string::npos);

    DotNetHost host;
    if (!host.Start(argv[1], MakeHost(world))) { std::printf("FAIL start: %s\\n", host.Error().c_str()); return 1; }
    const OcbManagedApi& api = host.Api();

    const fs::path scripts = fs::temp_directory_path() / ("ocb_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(scripts);
    Write(scripts / "Probe.cs", ProbeV1);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());

    // Unknown types and bad values are reported, not fatal.
    world.errors.clear();
    CHECK(api.create(1, "Nope", nullptr) == 0);
    CHECK(world.errors.size() == 1);

    // Lifecycle and properties.
    const OcbInstance a = api.create(1, "Probe", R"({"Offset":"1,2.5,3","Mode":"Fast","Text":"caf\\u00e9"})");
    const OcbInstance b = api.create(2, "Probe", nullptr);
    CHECK(a && b && a != b);
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Text") == "caf\\xc3\\xa9");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "0");
    api.tick(1.0, 0.5f);
    api.tick(1.5, 0.5f);
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Updates") == "2");
    api.fixed_tick(0.02f);
    CHECK(Property(api, a, "Fixed") == "1");
    CHECK(Property(api, a, "Result") == "0.020");
    CHECK(api.set_property(a, "Version", "abc") == 0);
    CHECK(api.set_property(a, "Missing", "1") == 0);
    CHECK(api.set_property(999, "Version", "1") == 0);

    // Units: 100 inches forward is 2.54 m along O3DE Y. A yaw of 90 degrees stays about Z.
    api.set_property(a, "Text", "move");
    api.tick(2, 0.5f);
    const OcbTransform moved = world.items[1].transform;
    CHECK(std::fabs(moved.position.y - 2.54f) < 1e-4f && std::fabs(moved.position.x) < 1e-4f);
    CHECK(std::fabs(moved.qz - 0.70710678f) < 1e-4f && std::fabs(moved.qw - 0.70710678f) < 1e-4f);
    api.set_property(a, "Text", "velocity");
    api.tick(2, 0.5f);
    CHECK(std::fabs(world.items[1].velocity.y - 2.54f) < 1e-4f);
    api.set_property(a, "Text", "trace");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "78.7 -1");
    api.set_property(a, "Text", "cvar");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "1000 True");

    // Editor description.
    std::string description(api.describe_types(nullptr, 0) + 1, '\\0');
    api.describe_types(description.data(), static_cast<int32_t>(description.size()));
    CHECK(description.find("\\"Offset\\"") != std::string::npos);

    // Broken code keeps the old version alive.
    const std::string before = Property(api, a, "Updates");
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Probe : Component { broken");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Version") == "1");

    // Good code replaces it, keeping handles, state and links between scripts.
    std::string v2 = Replace(ProbeV1, "Code => 1", "Code => 2");
    v2 = Replace(v2, "[Property] public string Text", "[Property] public int Added { get; set; } = 7;\\n    [Property] public string Text");
    Write(scripts / "Probe.cs", v2);
    CHECK(TickUntil(api, [&] { return Property(api, a, "Reloads") == "1"; }));
    CHECK(Property(api, a, "Result") == "friend v2");
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Added") == "7");
    CHECK(std::stoi(Property(api, a, "Updates")) > std::stoi(before));

    // Removing a class that is in use is refused.
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Other : Component { }");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Reloads") == "1");

    // A script that throws is paused, and the other one carries on.
    world.errors.clear();
    api.set_property(a, "Boom", "true");
    api.tick(3, 0.5f);
    const std::string stopped = Property(api, a, "Updates"), running = Property(api, b, "Updates");
    api.tick(3, 0.5f);
    CHECK(world.errors.size() == 1);
    CHECK(Property(api, a, "Updates") == stopped);
    CHECK(Property(api, b, "Updates") != running);

    CHECK(api.set_enabled(b, 0) == 1);
    CHECK(Property(api, b, "Disables") == "1");
    api.destroy(b);
    api.destroy(b);
    CHECK(Property(api, b, "Version") == "<none>");
    api.destroy(a);

    // The shipped samples, copied so the test never writes to them.
    world.errors.clear();
    CHECK(api.load_scripts(argv[2]) == 1);
    world.items[1] = { "Player", { { 0, 1, 0 }, 0, 0, 0, 1, 1 } };
    world.items[3] = { "Frame", { { 5, 0, 0 }, 0, 0, 0.70710678f, 0.70710678f, 1 } };
    world.items[2] = { "DoorA", { {}, 0, 0, 0, 1, 1 } };
    world.items[4] = { "DoorB", { { 50, 0, 0 }, 0, 0, 0, 1, 1 }, {}, 3 };
    const OcbInstance door = api.create(2, "Door", nullptr), far = api.create(4, "Door", nullptr);
    CHECK(door && far);
    api.tick(4, 0.1f);
    world.input["keyboard_key_alphanumeric_E"] = 1;
    for (int i = 0; i < 20; ++i) api.tick(4 + i * 0.1, 0.1f);
    CHECK(std::fabs(world.items[2].transform.qz - 0.70710678f) < 1e-3f); // open
    CHECK(std::fabs(world.items[4].transform.qz) < 1e-3f); // out of reach, still closed
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());
    CHECK(world.errors.empty());

    host.Stop();
    CHECK(!host.IsRunning());
    fs::remove_all(scripts);
    std::printf(g_failures ? "%d checks failed\\n" : "All bridge checks passed\\n", g_failures);
    return g_failures != 0;
}
'''

FILES['Tests/CMakeLists.txt'] = '''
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
'''

FILES['Tests/HeadersTests.c'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/OpenHeaders.h>
#include <OpenHeaders/Posix.h>
#include <OpenHeaders/StandardC.h>
#include <OpenHeaders/WindowsApi.h>

int main(int argc, char** argv)
{
    static const char* kinds[] = { "std", "posix", "win", "open", "gpl", "vendor", "none" };
    size_t found[7] = { 0 }, total[7] = { 0 }, i;
    int failures = 0;
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        const OpenHeadersEntry* entry = OpenHeaders_At(i);
        ++total[entry->kind];
        found[entry->kind] += entry->available != 0;
        failures += entry->kind == OPENHEADERS_KIND_STD && !entry->available && strcmp(entry->header, "threads.h") != 0;
        if (argc > 1 && strcmp(argv[1], "--list") == 0)
        {
            printf("%-4s %-7s %-36s %s\\n", entry->available ? "yes" : "", kinds[entry->kind], entry->requested, entry->note);
        }
    }
    for (i = 0; i < 7; ++i)
    {
        printf("%-7s %3zu of %3zu available\\n", kinds[i], found[i], total[i]);
    }
    failures += OpenHeaders_At(OpenHeaders_Count()) != NULL;
    failures += OpenHeaders_Find("no/such.h") != NULL || OpenHeaders_Find("") != NULL || OpenHeaders_Find(NULL) != NULL;
    failures += strcmp(OpenHeaders_Find("flac.h")->header, "FLAC/all.h") != 0;
    printf(failures ? "%d failures\\n" : "Header catalog passed\\n", failures);
    return failures != 0;
}
'''

FILES['Tests/PosixCpp.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// The umbrella headers must also compile as C++.
#include <OpenHeaders/OpenHeaders.h>
#include <OpenHeaders/Posix.h>
#include <OpenHeaders/StandardC.h>
#include <OpenHeaders/WindowsApi.h>
'''

FILES['Tests/test_convert_scene.py'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Scripts"))
import convert_scene  # noqa: E402


def multiply(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def from_euler(degrees):
    """X, then Y, then Z, the order O3DE uses for "Rotate"."""
    half = [math.radians(d) / 2 for d in degrees]
    x, y, z = [tuple(math.sin(h) if i == axis else 0.0 for i in range(3)) + (math.cos(h),) for axis, h in enumerate(half)]
    return multiply(multiply(x, y), z)


SCENE = {
    "GameObjects": [{
        "__guid": "a", "Name": "Door", "Position": "100,0,0", "Rotation": "0,0,0.70710678,0.70710678", "Scale": "1,1,4",
        "Components": [
            {"__type": "Door", "__guid": "c", "OpenAngle": 90, "Locked": True, "OnComponentStart": None, "Sounds": ["x"]},
            {"__type": "Sandbox.ModelRenderer", "Model": "door.vmdl"},
        ],
        "Children": [{"__guid": "b", "Name": "Handle", "Position": "0,10,0"}],
    }]
}


def component(entity, type_name):
    return next(c for c in entity["Components"].values() if c["$type"].endswith(type_name))


class ConvertScene(unittest.TestCase):
    def test_rotations_survive(self):
        for q in [(0, 0, 0, 1), (0.1, -0.2, 0.3, 0.9), (0.5, 0.5, -0.5, 0.5), (0, 0.70710678, 0, 0.70710678), (0.3, 0.6, 0.1, -0.7), (0, 0, 1, 0)]:
            size = math.sqrt(sum(v * v for v in q))
            back = from_euler(convert_scene.euler_degrees(q))
            self.assertAlmostEqual(abs(sum(a * b / size for a, b in zip(q, back))), 1, places=5, msg=q)

    def test_scene(self):
        prefab, unmapped = convert_scene.convert(SCENE, "Level")
        door, handle = prefab["Entities"].values()
        self.assertEqual((door["Name"], handle["Name"]), ("Door", "Handle"))
        placed = component(door, "TransformComponent")
        for got, want in zip(placed["Transform Data"]["Translate"], (0, 2.54, 0)):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(placed["Transform Data"]["Rotate"][2], 90, places=3)
        self.assertEqual(placed["Parent Entity"], prefab["ContainerEntity"]["Id"])
        self.assertEqual(component(handle, "TransformComponent")["Parent Entity"], door["Id"])
        self.assertEqual(component(door, "EditorEntitySortComponent")["Child Entity Order"], [handle["Id"]])
        script = component(door, "GenericComponentWrapper")["m_template"]
        self.assertEqual((script["Class"], script["Properties"]), ("Door", {"OpenAngle": "90", "Locked": "true"}))
        self.assertEqual([u["what"] for u in unmapped],
                         ["non-uniform scale averaged", "Door.Sounds", "component Sandbox.ModelRenderer"])
        self.assertEqual(prefab, convert_scene.convert(SCENE, "Level")[0], "conversion must be repeatable")

    def test_empty_scene(self):
        self.assertEqual(convert_scene.convert({"GameObjects": None}, "x")[0]["Entities"], {})

    def test_rejects_other_json(self):
        with self.assertRaises(ValueError):
            convert_scene.convert({"x": 1}, "x")


if __name__ == "__main__":
    unittest.main()
'''

FILES['gem.json'] = '''
{
    "gem_name": "OpenCryBridge",
    "version": "0.1.0",
    "display_name": "OpenCry Bridge (C# and s&box libraries)",
    "license": "Apache-2.0 OR MIT",
    "license_url": "https://opensource.org/licenses/MIT",
    "origin": "OpenCryBridge contributors",
    "origin_url": "",
    "type": "Code",
    "summary": "C# scripting with hot reload for O3DE, joined to the MIT-licensed s&box libraries through O3DE's CryCommon layer. No Source 2 and no closed packages.",
    "canonical_tags": ["Gem"],
    "user_tags": ["Scripting", "CSharp", "sbox", "Interop"],
    "platforms": ["Linux", "Windows"],
    "icon_path": "",
    "requirements": "The .NET 10 SDK. Run Scripts/setup.py once before building.",
    "documentation_url": "",
    "dependencies": [],
    "repo_uri": "",
    "compatible_engines": [],
    "engine_api_dependencies": []
}
'''

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser() / "OpenCryBridge"
    if root.exists():
        sys.exit(f"{root} already exists. Nothing was changed.")
    for name, text in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text[1:].encode("utf-8"))
    print(f"Wrote {len(FILES)} files to {root}")


main()
