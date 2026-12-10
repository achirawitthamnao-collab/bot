"""Run with: python -m unittest discover -s tests -v"""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from leveling_system import LeaderboardView, LevelingSystem


class FakeRole:
    def __init__(self, guild, role_id, position):
        self.guild = guild
        self.id = role_id
        self.position = position
        self.managed = False

    def is_default(self):
        return False

    def __le__(self, other):
        return self.position <= other.position

    def __ge__(self, other):
        return self.position >= other.position


class FakeMember:
    def __init__(self, member_id, top_role, roles=None):
        self.id = member_id
        self.top_role = top_role
        self.roles = list(roles or [])
        self.bot = False
        self.added_role_ids = []

    async def add_roles(self, role, *, reason=None):
        self.added_role_ids.append(role.id)
        self.roles.append(role)


class FakeGuild:
    def __init__(self, guild_id, owner_id, bot_can_manage_roles=True):
        self.id = guild_id
        self.owner_id = owner_id
        self.roles = {}
        self.me = SimpleNamespace(
            guild_permissions=SimpleNamespace(
                manage_roles=bot_can_manage_roles
            ),
            top_role=None,
        )

    def get_role(self, role_id):
        return self.roles.get(role_id)


class LevelRewardTests(unittest.IsolatedAsyncioTestCase):
    def make_system(self, guild, rewards):
        system = object.__new__(LevelingSystem)
        system.leveling_configs = {
            str(guild.id): {"level_rewards": rewards}
        }
        system.level_data = {}
        system._data_lock = asyncio.Lock()
        system._safe_save_level_data = Mock()
        system._send_levelup = AsyncMock()
        system._update_profile_card = AsyncMock()
        return system

    def make_guild_and_member(
        self, *, bot_can_manage_roles=True, bot_position=10, member_roles=None
    ):
        guild = FakeGuild(
            guild_id=100,
            owner_id=999,
            bot_can_manage_roles=bot_can_manage_roles,
        )
        guild.me.top_role = FakeRole(guild, role_id=900, position=bot_position)
        member_top_role = FakeRole(guild, role_id=901, position=1)
        member = FakeMember(200, member_top_role, member_roles)
        return guild, member

    def add_role(self, guild, role_id, position):
        role = FakeRole(guild, role_id, position)
        guild.roles[role_id] = role
        return role

    async def test_xp_award_crosses_multiple_levels_without_duplicate_roles(self):
        guild, member = self.make_guild_and_member()
        first_reward = self.add_role(guild, role_id=10, position=2)
        second_reward = self.add_role(guild, role_id=20, position=3)
        system = self.make_system(
            guild,
            {
                "1": first_reward.id,
                "2": second_reward.id,
                "3": first_reward.id,
            },
        )

        await system._award_xp(guild, member, 1000)

        self.assertEqual(system.level_data["100"]["200"]["xp"], 1000)
        self.assertEqual(member.added_role_ids, [first_reward.id, second_reward.id])

        # Replaying the same range must not grant roles already held.
        await system._award_level_rewards(guild, member, 0, 3)
        self.assertEqual(member.added_role_ids, [first_reward.id, second_reward.id])

    async def test_member_who_already_has_reward_role_does_not_get_it_again(self):
        guild, member = self.make_guild_and_member()
        reward = self.add_role(guild, role_id=10, position=2)
        member.roles.append(reward)
        system = self.make_system(guild, {"1": reward.id})

        await system._award_level_rewards(guild, member, 0, 1)

        self.assertEqual(member.added_role_ids, [])

    async def test_deleted_reward_role_is_skipped_while_other_rewards_are_awarded(self):
        guild, member = self.make_guild_and_member()
        active_reward = self.add_role(guild, role_id=20, position=3)
        system = self.make_system(
            guild, {"1": 10, "2": active_reward.id}
        )

        await system._award_level_rewards(guild, member, 0, 2)

        self.assertEqual(member.added_role_ids, [active_reward.id])

    async def test_reward_is_rejected_without_manage_roles_or_sufficient_hierarchy(self):
        for reason, can_manage_roles, bot_position, reward_position in (
            ("missing Manage Roles", False, 10, 2),
            ("bot role is too low", True, 5, 6),
        ):
            with self.subTest(reason=reason):
                guild, member = self.make_guild_and_member(
                    bot_can_manage_roles=can_manage_roles,
                    bot_position=bot_position,
                )
                reward = self.add_role(
                    guild, role_id=10, position=reward_position
                )
                system = self.make_system(guild, {"1": reward.id})

                await system._award_level_rewards(guild, member, 0, 1)

                self.assertEqual(member.added_role_ids, [])


class LeaderboardViewTests(unittest.IsolatedAsyncioTestCase):
    def make_interaction(self, guild_id):
        return SimpleNamespace(
            guild=SimpleNamespace(id=guild_id, name="Test server"),
            response=SimpleNamespace(
                send_message=AsyncMock(),
                edit_message=AsyncMock(),
            ),
        )

    async def test_navigation_buttons_are_disabled_at_page_boundaries(self):
        system = Mock()

        first_page = LeaderboardView(system, guild_id=100, page=1, page_count=3)
        self.assertTrue(first_page.previous_button.disabled)
        self.assertFalse(first_page.next_button.disabled)

        final_page = LeaderboardView(system, guild_id=100, page=3, page_count=3)
        self.assertFalse(final_page.previous_button.disabled)
        self.assertTrue(final_page.next_button.disabled)

    async def test_clicking_next_updates_page_and_button_boundaries(self):
        system = Mock()
        entries = [(Mock(), 100)] * 11
        embed = Mock()
        system._leaderboard_entries.return_value = entries
        system._build_leaderboard_embed.return_value = embed
        view = LeaderboardView(system, guild_id=100, page=1, page_count=2)
        interaction = self.make_interaction(guild_id=100)

        await view.next_button.callback(interaction)

        self.assertEqual(view.page, 2)
        self.assertFalse(view.previous_button.disabled)
        self.assertTrue(view.next_button.disabled)
        system._build_leaderboard_embed.assert_called_once_with(
            interaction.guild, entries, 2
        )
        interaction.response.edit_message.assert_awaited_once_with(
            content=None,
            embed=embed,
            view=view,
            allowed_mentions=unittest.mock.ANY,
        )

    async def test_refresh_uses_latest_xp_entries_without_changing_page(self):
        system = Mock()
        updated_entries = [(Mock(), 900), (Mock(), 450)]
        embed = Mock()
        system._leaderboard_entries.return_value = updated_entries
        system._build_leaderboard_embed.return_value = embed
        view = LeaderboardView(system, guild_id=100, page=1, page_count=1)
        interaction = self.make_interaction(guild_id=100)

        await view.refresh_button.callback(interaction)

        self.assertEqual(view.page, 1)
        self.assertEqual(view.page_count, 1)
        self.assertTrue(view.previous_button.disabled)
        self.assertTrue(view.next_button.disabled)
        self.assertFalse(view.refresh_button.disabled)
        system._build_leaderboard_embed.assert_called_once_with(
            interaction.guild, updated_entries, 1
        )
        interaction.response.edit_message.assert_awaited_once_with(
            content=None,
            embed=embed,
            view=view,
            allowed_mentions=unittest.mock.ANY,
        )

    async def test_refresh_moves_to_last_page_when_leaderboard_shrinks(self):
        system = Mock()
        entries = [(Mock(), 1000 - index) for index in range(11)]
        embed = Mock()
        system._leaderboard_entries.return_value = entries
        system._build_leaderboard_embed.return_value = embed
        view = LeaderboardView(system, guild_id=100, page=3, page_count=3)
        interaction = self.make_interaction(guild_id=100)

        await view.refresh_button.callback(interaction)

        self.assertEqual(view.page_count, 2)
        self.assertEqual(view.page, 2)
        self.assertFalse(view.previous_button.disabled)
        self.assertTrue(view.next_button.disabled)
        self.assertFalse(view.refresh_button.disabled)
        system._build_leaderboard_embed.assert_called_once_with(
            interaction.guild, entries, 2
        )
        interaction.response.edit_message.assert_awaited_once_with(
            content=None,
            embed=embed,
            view=view,
            allowed_mentions=unittest.mock.ANY,
        )

    async def test_view_rejects_interaction_from_another_guild(self):
        view = LeaderboardView(Mock(), guild_id=100, page=1, page_count=2)
        interaction = self.make_interaction(guild_id=200)

        allowed = await view.interaction_check(interaction)

        self.assertFalse(allowed)
        interaction.response.send_message.assert_awaited_once_with(
            "❌ ปุ่มนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์ที่แสดงอันดับนี้",
            ephemeral=True,
        )


if __name__ == "__main__":
    unittest.main()
