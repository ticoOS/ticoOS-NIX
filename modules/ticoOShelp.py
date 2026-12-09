import tkinter as tk 

colors = {
        "bg": "#FFFFFF",
        "fg": "#000000",
        "btn": "#C0C0C0",
        "tl": "#7CB9E8"
        }

commands = {
        "SUPER + Q": "terminal(kitty)",
        "SUPER + SPACE": "ROFI (aplicativos)",
        "SUPER + C": "fechar janela",
        "SUPER + M": "sair do hyprland (TTY)",
        "SUPER + H": "comandos básicos",
        "SUPER + E": "yazi (gerenciador de arquivos)",
        "SUPER + 1...9": "trocar de workspaces",
        "SUPER + SHIFT + 1...9": "mover as janelas entre workspaces",
        "PRINT": "screenshot",
        "PRINT + SHIFT": "screenshot em area",
        }

def createWindow(title, res, bg):
    window = tk.Tk()

    window.title(title)
    window.resizable(False, False)
    window.configure(bg=bg)
    window.geometry(res)

    return window

def createTitle(win, text):
    title = tk.Label(win, text=text, bg=colors["bg"], fg=colors["fg"], justify="center", font=("Fixedsys", 12, "bold"))
    title.pack(fill="x", padx=6, pady=6)

def createLabel(win, text):
    Label = tk.Label(win, text=text, bg=colors["bg"], fg=colors["fg"], justify="center", font=("Courier", 10, "bold"))
    Label.pack(anchor="w", padx=20, pady=2)

def createButton(win, text):
    Button = tk.Button(win, text=text, width=15, bg=colors["btn"], justify="center", command=win.destroy)
    Button.pack(pady=15)
def createCommandDisplay(win, cmdList):
    for key, action in cmdList.items():
        displayText = f"{key} -> {action}"
        createLabel(win, displayText)

window = createWindow("Comandos básicos do ticoOS", "720x450", colors["tl"])

createTitle(window, "Comandos Basicos do ticoOS")

createCommandDisplay(window, commands)

createButton(window, "Fechar")

window.mainloop()

