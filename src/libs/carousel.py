import discord


class CarouselView(discord.ui.View):
    def __init__(self, parts: list[str], author_id: int):
        super().__init__(timeout=180)

        self.parts = parts
        self.author_id = author_id
        self.index = 0

        self.prev_button.disabled = True
        self.next_button.disabled = len(parts) <= 1

    async def interaction_check(
        self,
        interaction: discord.Interaction
    ) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "These pages belong to someone else!",
                ephemeral=True
            )
            return False

        return True

    async def update_message(
        self,
        interaction: discord.Interaction
    ) -> None:
        self.prev_button.disabled = self.index == 0
        self.next_button.disabled = self.index == len(self.parts) - 1

        content = (
            f"{self.parts[self.index]}\n\n"
            f"-# Page {self.index + 1}/{len(self.parts)}"
        )

        await interaction.response.edit_message(
            content=content,
            view=self
        )

    @discord.ui.button(
        label="⬅ Prev",
        style=discord.ButtonStyle.secondary
    )
    async def prev_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        self.index -= 1
        await self.update_message(interaction)

    @discord.ui.button(
        label="Next ➡",
        style=discord.ButtonStyle.secondary
    )
    async def next_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        self.index += 1
        await self.update_message(interaction)
