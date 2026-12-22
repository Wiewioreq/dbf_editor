"""Read-only-first DBF browser with explicitly confirmed field edits."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from dbf_tool import DBF


def main():
    root = tk.Tk()
    root.title("DBF Editor — standalone demo")
    root.geometry("840x480")
    bar = ttk.Frame(root, padding=8)
    bar.pack(fill="x")
    view = ttk.Treeview(root, show="headings")
    view.pack(fill="both", expand=True, padx=8, pady=8)
    current = None
    def load(path):
        nonlocal current
        current = DBF(path)
        view.delete(*view.get_children())
        columns = ["record"] + [f.name for f in current.fields]
        view["columns"] = columns
        for c in columns:
            view.heading(c, text=c)
            view.column(c, width=120)
        for index, row in current.records():
            view.insert("", "end", iid=str(index), values=[index] + [row[k] for k in columns[1:]])
    def open_file():
        path = filedialog.askopenfilename(filetypes=[("DBF tables", "*.dbf")])
        if path:
            try:
                load(Path(path))
            except Exception as exc:
                messagebox.showerror("Cannot open", str(exc))
    def edit():
        if current is None or not view.selection():
            return
        index = int(view.selection()[0])
        name = simpledialog.askstring("Field", "Field to edit: " + ", ".join(f.name for f in current.fields))
        if not name:
            return
        value = simpledialog.askstring("New value", f"New value for {name}:")
        if value is None or not messagebox.askyesno("Confirm edit", "Create an original-file backup and apply this edit?"):
            return
        try:
            backup = current.edit(index, name, value)
            load(current.path)
            messagebox.showinfo("Saved", f"Original preserved in {backup.name}")
        except Exception as exc:
            messagebox.showerror("Edit failed", str(exc))
    def export():
        if current is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if path:
            try:
                current.export_csv(Path(path))
            except Exception as exc:
                messagebox.showerror("Export failed", str(exc))
    ttk.Button(bar, text="Open DBF", command=open_file).pack(side="left")
    ttk.Button(bar, text="Edit selected row", command=edit).pack(side="left", padx=8)
    ttk.Button(bar, text="Export CSV", command=export).pack(side="left")
    root.mainloop()


if __name__ == "__main__":
    main()
