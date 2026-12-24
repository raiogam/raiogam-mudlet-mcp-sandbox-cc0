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
