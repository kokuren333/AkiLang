"""Error type for AkiraLang, carrying file/line/col for the CLI format."""


class AkiraError(Exception):
    def __init__(self, filename, line, col, message, code=2):
        super().__init__(message)
        self.filename = filename
        self.line = line
        self.col = col
        self.message = message
        self.code = code

    def format(self):
        return f"error: {self.filename}:{self.line}:{self.col}: {self.message}"
