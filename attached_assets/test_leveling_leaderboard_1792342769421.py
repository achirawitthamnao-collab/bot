"""Regression tests for XP leaderboard ordering, ranking, and guild isolation."""

import unittest

from leveling_system import LEADERBOARD_PAGE_SIZE, LevelingSystem


class FakeMember:
    def __init__(self, member_id, display_name, *, bot=False):
        self.id = member_id
        self.display_name = display_name
        self.bot = bot
        self.mention = f"<@{member_id}>"


class FakeGuild:
    def __init__(self, guild_id, members):
        self.id = guild_id
        self.name = f"Guild {guild_id}"
        self.members = {member.id: member for member in members}

    def get_member(self, member_id):
        return self.members.get(member_id)


class LeaderboardTests(unittest.TestCase):
    def make_system(self, level_data):
        system = object.__new__(LevelingSystem)
        system.level_data = level_data
        return system

    def test_entries_sort_by_descending_xp_and_embed_shows_correct_levels(self):
        members = [
            FakeMember(1, "Newcomer"),
            FakeMember(2, "Veteran"),
            FakeMember(3, "Rookie"),
        ]
        guild = FakeGuild(100, members)
        system = self.make_system(
            {
                "100": {
                    "1": {"xp": 100},
                    "2": {"xp": 900},
                    "3": {"xp": 400},
                }
            }
        )

        entries = system._leaderboard_entries(guild)
        embed = system._build_leaderboard_embed(guild, entries, page=1)

        self.assertEqual(
            [(member.display_name, xp) for member, xp in entries],
            [("Veteran", 900), ("Rookie", 400), ("Newcomer", 100)],
        )
        self.assertIn("**#1** <@2> — เลเวล **3** • **900 XP**", embed.description)
        self.assertIn("**#2** <@3> — เลเวล **2** • **400 XP**", embed.description)
        self.assertIn("**#3** <@1> — เลเวล **1** • **100 XP**", embed.description)

    def test_equal_xp_uses_shared_rank_across_page_boundary(self):
        members = [FakeMember(1, "First")] + [
            FakeMember(member_id, f"Member {member_id}")
            for member_id in range(2, 12)
        ]
        guild = FakeGuild(100, members)
        records = {"1": {"xp": 900}}
        records.update(
            {str(member_id): {"xp": 400} for member_id in range(2, 12)}
        )
        system = self.make_system({"100": records})

        entries = system._leaderboard_entries(guild)
        first_page = system._build_leaderboard_embed(guild, entries, page=1)
        second_page = system._build_leaderboard_embed(guild, entries, page=2)
        tied_entries = [entry for entry in entries if entry[1] == 400]

        self.assertEqual(len(tied_entries), 10)
        for member, _ in tied_entries:
            description_count = (
                first_page.description + second_page.description
            ).count(f"**#2** {member.mention}")
            self.assertEqual(
                description_count,
                1,
                f"{member.display_name} should have shared rank #2",
            )

        self.assertEqual(len(entries[:LEADERBOARD_PAGE_SIZE]), LEADERBOARD_PAGE_SIZE)
        self.assertEqual(len(entries[LEADERBOARD_PAGE_SIZE:]), 1)
        self.assertEqual(first_page.description.count("**#2**"), 9)
        self.assertEqual(second_page.description.count("**#2**"), 1)

    def test_entries_exclude_bots_departed_members_and_nonpositive_xp(self):
        active = FakeMember(1, "Active")
        bot = FakeMember(2, "Bot", bot=True)
        guild = FakeGuild(100, [active, bot])
        system = self.make_system(
            {
                "100": {
                    "1": {"xp": 250},
                    "2": {"xp": 900},
                    "3": {"xp": 800},  # No longer a member of this guild.
                    "4": {"xp": 0},
                    "5": {"xp": "invalid"},
                }
            }
        )

        entries = system._leaderboard_entries(guild)

        self.assertEqual(entries, [(active, 250)])

    def test_pagination_splits_entries_without_duplicates_or_omissions(self):
        members = [
            FakeMember(member_id, f"Member {member_id}")
            for member_id in range(1, 13)
        ]
        guild = FakeGuild(100, members)
        records = {
            str(member_id): {"xp": member_id * 100}
            for member_id in range(1, 13)
        }
        system = self.make_system({"100": records})

        entries = system._leaderboard_entries(guild)
        first_page = system._build_leaderboard_embed(guild, entries, page=1)
        second_page = system._build_leaderboard_embed(guild, entries, page=2)

        first_page_ids = [
            member.id for member, _ in entries[:LEADERBOARD_PAGE_SIZE]
        ]
        second_page_ids = [
            member.id for member, _ in entries[LEADERBOARD_PAGE_SIZE:]
        ]
        self.assertEqual(len(first_page_ids), 10)
        self.assertEqual(len(second_page_ids), 2)
        self.assertEqual(set(first_page_ids) & set(second_page_ids), set())
        self.assertEqual(
            first_page_ids + second_page_ids,
            [member.id for member, _ in entries],
        )
        for member, _ in entries[:LEADERBOARD_PAGE_SIZE]:
            self.assertIn(member.mention, first_page.description)
            self.assertNotIn(member.mention, second_page.description)
        for member, _ in entries[LEADERBOARD_PAGE_SIZE:]:
            self.assertNotIn(member.mention, first_page.description)
            self.assertIn(member.mention, second_page.description)
        self.assertIn("หน้า 1/2", first_page.footer.text)
        self.assertIn("หน้า 2/2", second_page.footer.text)
        self.assertIn("สมาชิกที่มี XP 12 คน", second_page.footer.text)

    def test_records_from_other_guild_do_not_appear_or_affect_local_rank(self):
        local_member = FakeMember(1, "Local")
        foreign_member = FakeMember(2, "Foreign")
        guild = FakeGuild(100, [local_member, foreign_member])
        system = self.make_system(
            {
                "100": {"1": {"xp": 400}},
                "200": {
                    "1": {"xp": 9000},
                    "2": {"xp": 5000},
                },
            }
        )

        entries = system._leaderboard_entries(guild)
        embed = system._build_leaderboard_embed(guild, entries, page=1)

        self.assertEqual(entries, [(local_member, 400)])
        self.assertIn(local_member.mention, embed.description)
        self.assertNotIn(foreign_member.mention, embed.description)
        self.assertNotIn("5,000 XP", embed.description)
        self.assertNotIn("9,000 XP", embed.description)


if __name__ == "__main__":
    unittest.main()
