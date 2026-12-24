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
