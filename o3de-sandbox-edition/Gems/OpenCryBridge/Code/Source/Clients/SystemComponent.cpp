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
                buffer[count] = '\0';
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
            AZStd::string text(length + 1, '\0');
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
