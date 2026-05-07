class Menu:
    def __init__(self):
        self.options = [
            "Measure HR",
            "HRV Analysis",
            "Kubios",
            "History"
        ]
        self.index = 0

    def move_up(self):
        self.index = (self.index - 1) % len(self.options)

    def move_down(self):
        self.index = (self.index + 1) % len(self.options)

    def get_selected(self):
        return self.options[self.index]
