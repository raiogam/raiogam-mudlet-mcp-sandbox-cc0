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
            AZ_Printf("C#", "%s\n", message);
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
