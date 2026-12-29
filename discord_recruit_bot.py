import os
import discord
from discord.ext import commands

# Discord Developer Portalで発行したBot Tokenを環境変数 DISCORD_TOKEN に設定してください。
TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError("環境変数 DISCORD_TOKEN が設定されていません。")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

MAPS = [
    "零号ダム",
    "ラヤリ渓谷",
    "スペースシティ",
    "ブラケッシュ",
    "タイドプリズン",
    "原子力発電所",
]


def recruitment_embed(map_name: str, host: discord.Member | discord.User,
                      members: dict[int, str], recruit_slots: int,
                      closed: bool = False) -> discord.Embed:
    remaining = max(0, recruit_slots - (len(members) - 1))
    status = "🔒 募集終了" if closed else ("🎉 満員！" if remaining == 0 else "✅ 募集受付中")

    embed = discord.Embed(
        title="✨ 一緒に遊ぼうよ！ 💖",
        description=f"**{host.display_name}** がメンバーを探してるよ！",
        color=discord.Color.from_rgb(235, 105, 174),
    )
    embed.add_field(name="📍 行き先", value=f"**{map_name}**", inline=True)
    embed.add_field(name="👥 募集人数", value=f"**あと {remaining} 人**", inline=True)

    member_lines = "\n".join(f"• {name}" for name in members.values())
    embed.add_field(name="👥 参加中のメンバー", value=member_lines, inline=False)
    embed.add_field(
        name="募集状況",
        value=status,
        inline=False,
    )
    embed.set_footer(text="この募集は開始から1時間で終了します。")
    return embed


class ModeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

    @discord.ui.button(
        label="🔎 オペレーションズ",
        style=discord.ButtonStyle.primary,
        custom_id="recruit:operations",
    )
    async def operations(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(
            content="**どのマップにいく？ ✨**",
            embed=None,
            view=MapView(),
        )


class MapView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        for index, map_name in enumerate(MAPS):
            button = discord.ui.Button(
                label=map_name,
                style=discord.ButtonStyle.danger,
                custom_id=f"recruit:map:{index}",
                row=index // 2,
            )
            button.callback = self.make_callback(map_name)
            self.add_item(button)

    def make_callback(self, map_name: str):
        async def callback(interaction: discord.Interaction):
            await interaction.response.edit_message(
                content=f"**📍 {map_name}**\n何人募集する？ 💕\n（募集主とは別に、最大2人まで募集できるよ）",
                embed=None,
                view=PartySizeView(map_name),
            )
        return callback


class PartySizeView(discord.ui.View):
    def __init__(self, map_name: str):
        super().__init__(timeout=300)
        self.map_name = map_name

    @discord.ui.button(label="👤 1人募集", style=discord.ButtonStyle.secondary)
    async def one_person(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.start_recruitment(interaction, 1)

    @discord.ui.button(label="👥 2人募集", style=discord.ButtonStyle.success)
    async def two_people(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.start_recruitment(interaction, 2)

    async def start_recruitment(self, interaction: discord.Interaction, recruit_slots: int):
        host = interaction.user
        members = {host.id: host.display_name}
        view = RecruitmentView(
            map_name=self.map_name,
            host=host,
            members=members,
            recruit_slots=recruit_slots,
            recruitment_message=interaction.message,
        )
        embed = recruitment_embed(self.map_name, host, members, recruit_slots)
        await interaction.response.edit_message(
            content="✅ 募集を開始したよっ ✨",
            embed=embed,
            view=view,
        )


class RecruitmentView(discord.ui.View):
    def __init__(self, map_name: str, host: discord.Member | discord.User,
                 members: dict[int, str], recruit_slots: int,
                 recruitment_message: discord.Message | None = None):
        super().__init__(timeout=3600)
        self.recruitment_message = recruitment_message
        self.map_name = map_name
        self.host = host
        self.members = members
        self.recruit_slots = recruit_slots

    @discord.ui.button(
        label="👋 参加するっ！ 💖",
        style=discord.ButtonStyle.success,
        custom_id="recruit:join",
    )
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user

        if user.id in self.members:
            await interaction.response.send_message(
                "もう参加メンバーに入っているよ！",
                ephemeral=True,
            )
            return

        if len(self.members) >= self.recruit_slots + 1:
            button.disabled = True
            await interaction.response.edit_message(
                embed=recruitment_embed(
                    self.map_name, self.host, self.members,
                    self.recruit_slots, closed=True
                ),
                view=self,
            )
            return

        self.members[user.id] = user.display_name
        full = len(self.members) >= self.recruit_slots + 1
        if full:
            button.disabled = True

        await interaction.response.edit_message(
            embed=recruitment_embed(
                self.map_name, self.host, self.members,
                self.recruit_slots, closed=full
            ),
            view=self,
        )

        if full:
            await interaction.followup.send("🎉 メンバーが集まったよ！募集は満員です。")

    async def on_timeout(self):
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True
        # timeout後も募集メッセージを残し、参加ボタンだけ無効にする
        if self.recruitment_message:
            try:
                await self.recruitment_message.edit(
                    embed=recruitment_embed(
                        self.map_name, self.host, self.members,
                        self.recruit_slots, closed=True
                    ),
                    view=self,
                )
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass


@bot.event
async def on_ready():
    print(f"ログインしました: {bot.user}")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if message.content.strip() == "メンバー募集":
        embed = discord.Embed(
            title="💝 デルタフォース出撃準備！ 💖",
            description="モードを選んでねっ！",
            color=discord.Color.from_rgb(235, 105, 174),
        )
        view = ModeView()
        await message.channel.send(embed=embed, view=view)

    await bot.process_commands(message)


bot.run(TOKEN)
