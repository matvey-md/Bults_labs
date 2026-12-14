"""Окно приложения «Тепловая защита сервопривода» (Tkinter)."""

import tkinter as tk                       # основная библиотека окон
from tkinter import ttk, messagebox        # ttk - современные виджеты, messagebox - диалоги

from servo_model import ProtectedServo, ALARM   # классы модели (сами они tkinter не используют)


class ServoApp(tk.Tk):
    """Главное окно. Наследует tk.Tk, хранит ссылку на модель, передаёт ей команды
    и отображает её состояние. Расчётов модели в этом классе нет."""

    # ----- константы окна -----
    DT = 0.1            # период таймера, с (раз в 0.1 с вызывается _tick)
    TIME_SCALE = 5      # ускорение: за один тик модель считает 0.1 * 5 = 0.5 с
    HIST_LEN = 300      # сколько последних точек температуры хранить для графика
    W, H = 360, 170     # размер холста (Canvas), пикселей
    T_MIN, T_MAX = 20.0, 100.0   # диапазон шкалы графика по температуре, °C

    COLOR_OK = "#2e9d3a"      # зелёный цвет индикатора «НОРМА»
    COLOR_ALARM = "#d62828"   # красный цвет индикатора «АВАРИЯ»

    def __init__(self, servo):
        super().__init__()                      # создаём само окно (конструктор tk.Tk)
        self.title("Тепловая защита сервопривода")
        self.resizable(False, False)            # размер окна менять нельзя
        self.servo = servo                      # ссылка на объект модели
        self.history = []                       # список температур для графика
        self.running = False                    # идёт ли моделирование (кнопка «Старт / Пауза»)
        self.was_alarm = False                  # была ли авария на прошлом тике (чтобы предупредить один раз)
        # Связанные переменные: при их изменении виджеты обновляются сами
        self.current_var = tk.DoubleVar(value=0.0)    # значение ползунка тока
        self.entry_var = tk.StringVar(value="0.0")    # текст в поле ввода тока
        self.info = tk.StringVar()                    # строка состояния внизу окна
        self._build_widgets()                   # создаём все виджеты
        self._redraw()                          # первая отрисовка
        self.after(int(self.DT * 1000), self._tick)   # запускаем таймер: через 100 мс вызвать _tick

    # ---------- создание виджетов ----------
    def _build_widgets(self):
        # Холст для графика температуры, слева (колонка 0)
        self.canvas = tk.Canvas(self, width=self.W, height=self.H, bg="white")
        self.canvas.grid(row=0, column=0, padx=5, pady=5)

        # Рамка с элементами управления, справа (колонка 1)
        panel = ttk.LabelFrame(self, text="Управление")
        panel.grid(row=0, column=1, sticky="n", padx=5, pady=5)

        # Ползунок тока: от 0 до max_current, связан с current_var,
        # при перемещении вызывает _on_scale
        ttk.Label(panel, text="Ток, А:").pack(anchor="w")
        self.scale = ttk.Scale(panel, from_=0.0, to=self.servo.max_current,
                               variable=self.current_var,
                               command=self._on_scale)
        self.scale.pack(fill="x", pady=3)

        # Поле ввода тока с клавиатуры; по Enter и по кнопке вызывается _on_entry
        ttk.Label(panel, text="Ввод тока, А:").pack(anchor="w")
        entry = ttk.Entry(panel, textvariable=self.entry_var, width=10)
        entry.pack(fill="x")
        entry.bind("<Return>", self._on_entry)       # привязка события «нажат Enter»
        ttk.Button(panel, text="Применить",
                   command=self._on_entry).pack(fill="x", pady=2)

        # Кнопки управления моделированием
        ttk.Button(panel, text="Старт / Пауза",
                   command=self._toggle).pack(fill="x", pady=2)
        self.btn_reset = ttk.Button(panel, text="Сброс аварии",
                                    command=self._reset_alarm)
        self.btn_reset.pack(fill="x", pady=2)
        ttk.Button(panel, text="Полный сброс",
                   command=self._full_reset).pack(fill="x", pady=2)

        # Индикатор температуры (полоса от 0 до T_MAX)
        ttk.Label(panel, text="Температура:").pack(anchor="w", pady=(8, 0))
        self.bar = ttk.Progressbar(panel, maximum=self.T_MAX, length=140)
        self.bar.pack(fill="x")

        # Индикатор состояния: цвет фона Label меняется по состоянию защиты
        self.lamp = tk.Label(panel, text="НОРМА", fg="white",
                             bg=self.COLOR_OK, font=("Arial", 12, "bold"))
        self.lamp.pack(fill="x", pady=8)

        # Строка состояния под всем окном; текст берётся из переменной self.info
        ttk.Label(self, textvariable=self.info).grid(row=1, column=0,
                                                     columnspan=2)

    # ---------- обработчики событий ----------
    def _on_scale(self, value):
        """Ползунок сдвинули: передаём значение в модель."""
        try:
            self.servo.current = round(float(value), 2)       # сеттер модели проверит диапазон
            self.entry_var.set(f"{self.servo.current:.2f}")   # синхронизируем поле ввода
        except (ValueError, RuntimeError):
            # модель отказала (например, авария) - возвращаем ползунок к реальному значению
            self.current_var.set(self.servo.current)

    def _on_entry(self, _event=None):
        """Ток введён с клавиатуры: разбираем текст и передаём в модель."""
        try:
            text = self.entry_var.get().strip().replace(",", ".")   # «4,5» -> «4.5»
            try:
                value = float(text)                   # превращаем текст в число
            except ValueError:
                # текст не число - заменяем системное сообщение на понятное
                raise ValueError("Введите число, например 4.5") from None
            self.servo.current = value                # проверка диапазона - внутри свойства модели
            self.current_var.set(value)               # двигаем ползунок
        except (ValueError, RuntimeError) as err:
            messagebox.showerror("Ошибка", str(err))  # окно с ошибкой, программа продолжает работать
            self.entry_var.set(f"{self.servo.current:.2f}")   # возвращаем последнее принятое значение

    def _toggle(self):
        """Кнопка «Старт / Пауза»: переключаем флаг моделирования."""
        self.running = not self.running

    def _reset_alarm(self):
        """Кнопка «Сброс аварии»: просим модель снять аварию."""
        try:
            self.servo.reset_alarm()                  # модель сама проверит, остыл ли привод
        except ValueError as err:
            messagebox.showerror("Сброс невозможен", str(err))
        self._redraw()

    def _full_reset(self):
        """Кнопка «Полный сброс»: всё в исходное состояние."""
        self.running = False
        self.servo.reset()
        self.current_var.set(0.0)
        self.entry_var.set("0.0")
        self.history.clear()                          # стираем график
        self.was_alarm = False
        self._redraw()

    def _tick(self):
        """Таймер моделирования: вызывается каждые DT секунд через after().
        Цикла с sleep нет, поэтому окно не «замораживается»."""
        if self.running:
            self.servo.step(self.DT * self.TIME_SCALE)    # один шаг модели
            self.history.append(self.servo.temperature)   # запоминаем температуру для графика
            del self.history[:-self.HIST_LEN]             # оставляем только последние HIST_LEN точек
            # авария возникла именно на этом тике?
            if self.servo.state == ALARM and not self.was_alarm:
                self.current_var.set(0.0)                 # ток обнулён моделью - показываем это
                self.entry_var.set("0.0")
                self._redraw()
                messagebox.showwarning(
                    "Тепловая защита",
                    "Перегрев! Привод обесточен, выполнен аварийный останов")
            self.was_alarm = self.servo.state == ALARM    # запоминаем состояние для следующего тика
            self._redraw()
        self.after(int(self.DT * 1000), self._tick)       # планируем следующий вызов (замыкаем цикл)

    # ---------- отрисовка ----------
    def _y(self, temp):
        """Переводит температуру в координату y на холсте (0 - верх, H - низ)."""
        frac = (temp - self.T_MIN) / (self.T_MAX - self.T_MIN)   # доля от 0 до 1 по шкале
        return self.H - 10 - frac * (self.H - 20)                # чем жарче, тем выше

    def _redraw(self):
        """Перерисовывает холст и обновляет индикаторы по текущему состоянию модели."""
        cv, s = self.canvas, self.servo
        cv.delete("all")                              # стираем старый рисунок
        # красная пунктирная линия - порог аварии
        cv.create_line(0, self._y(s.t_trip), self.W, self._y(s.t_trip),
                       fill="red", dash=(4, 2))
        cv.create_text(5, self._y(s.t_trip) - 8, anchor="w", fill="red",
                       text=f"порог {s.t_trip:.0f} °C")
        # оранжевая пунктирная линия - температура, при которой разрешён сброс
        cv.create_line(0, self._y(s.t_reset), self.W, self._y(s.t_reset),
                       fill="orange", dash=(4, 2))
        cv.create_text(5, self._y(s.t_reset) - 8, anchor="w", fill="orange",
                       text=f"сброс {s.t_reset:.0f} °C")
        # синяя линия - график температуры по накопленной истории
        if len(self.history) > 1:
            step = self.W / self.HIST_LEN             # ширина одной точки по горизонтали
            pts = [v for i, t in enumerate(self.history)
                   for v in (i * step, self._y(t))]   # плоский список x1, y1, x2, y2, ...
            cv.create_line(*pts, fill="blue", width=2)
        alarm = s.state == ALARM
        self.bar["value"] = s.temperature             # заполняем полосу температуры
        # индикатор: текст и цвет по состоянию
        self.lamp.config(text=s.state,
                         bg=self.COLOR_ALARM if alarm else self.COLOR_OK)
        # при аварии ползунок блокируется (менять ток нельзя)
        self.scale.state(["disabled"] if alarm else ["!disabled"])
        # кнопка «Сброс аварии» доступна только при аварии
        self.btn_reset.state(["!disabled" if alarm else "disabled"])
        self.info.set(str(s))                         # строка внизу берётся из __str__ модели


def main():
    """Создаёт модель и окно, запускает главный цикл."""
    servo = ProtectedServo("SERVO-1", t_trip=80.0, t_reset=60.0)
    app = ServoApp(servo)       # окно получает ссылку на модель
    app.mainloop()              # главный цикл: ждёт события и вызывает обработчики


# main() запускается только при прямом запуске файла
if __name__ == "__main__":
    main()
