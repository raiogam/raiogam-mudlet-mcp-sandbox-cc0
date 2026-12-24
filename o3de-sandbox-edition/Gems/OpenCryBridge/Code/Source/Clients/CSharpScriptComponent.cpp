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
