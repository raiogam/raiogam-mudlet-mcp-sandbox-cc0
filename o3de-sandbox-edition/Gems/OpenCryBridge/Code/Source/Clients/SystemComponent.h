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
