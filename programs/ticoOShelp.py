import tkinter as tk 
janela = tk.Tk()
janela.title("Comandos básicos do ticoOS")
janela.geometry("540x440")
janela.configure(bg="#7CB9E8")

título = tk.Label(janela, text=" guia rápido do ticoOS", bg="#000080", fg="white", font=("Fixedsys", 12, "bold"))
título.pack(fill="x", padx=6, pady=6)

comandos = """
SUPER + Q -> terminal(kitty) 
SUPER + SPACE -> ROFI (aplicativos)
SUPER + C -> fechar janela
SUPER + M -> sair do hyprland (TTY)
SUPER + H -> comandos básicos
SUPER + E -> yazi (gerenciador de arquivos)
SUPER + 1...9 -> trocar de workspaces
SUPER + SHIFT + 1...9 -> mover as janelas entre workspaces
PRINT -> screenshot
PRINT + SHIFT -> screenshot em area """

lista = tk.Label(janela, text=comandos, bg="#7CB9E8", fg="black", justify="left", font=("Courier", 10, "bold"))
lista.pack(padx=15, pady=5, anchor="w")

botão = tk.Button(janela, text="fechar", width=15, bg="#C0C0C0", command=janela.destroy)
botão.pack(pady=15)

janela.mainloop()

      
