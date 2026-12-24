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
