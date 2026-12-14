"""Модель тепловой защиты сервопривода (вариант 5).

Этот модуль НЕ импортирует tkinter: классы модели не зависят от окна,
поэтому их можно проверять просто запуском файла (см. main() внизу).
"""

# Строки-состояния привода. Вынесены в константы, чтобы не ошибиться в написании
NORMAL = "НОРМА"
ALARM = "АВАРИЯ"


class Servo:
    """Базовый класс: сервопривод с нагревом от тока (без защиты).

    Нагрев описывается уравнением теплового баланса первого порядка:
        C * dT/dt = I^2 * R - (T - T_среды) / R_тепл
    где I^2 * R - тепло, выделяемое обмоткой, а второе слагаемое - отвод тепла в среду.
    """

    def __init__(self, name, max_current=6.0, resistance=0.8,
                 r_thermal=2.5, heat_capacity=20.0, t_ambient=25.0):
        # Параметры привода сохраняем в атрибутах объекта (self.* - данные экземпляра)
        self.name = name                    # имя привода (для вывода на экран)
        self.max_current = max_current      # предельно допустимый ток, А
        self.resistance = resistance        # сопротивление обмотки R, Ом
        self.r_thermal = r_thermal          # тепловое сопротивление R_тепл, К/Вт
        self.heat_capacity = heat_capacity  # теплоёмкость C, Дж/К
        self.t_ambient = t_ambient          # температура окружающей среды, °C
        self.reset()                        # задаём начальное состояние (ток 0, привод холодный)

    def reset(self):
        """Возвращает привод в исходное состояние."""
        self._current = 0.0                 # ток, А (с «_» - защищённый атрибут, доступ через свойство)
        self._temperature = self.t_ambient  # привод холодный: температура равна температуре среды

    # ---------- ИНКАПСУЛЯЦИЯ: доступ к току и температуре через свойства ----------
    @property
    def current(self):
        """Чтение тока: servo.current"""
        return self._current

    @current.setter
    def current(self, value):
        """Запись тока: servo.current = 4.0 - срабатывает проверка значения."""
        if not 0.0 <= value <= self.max_current:     # ток вне допустимого диапазона?
            raise ValueError(                         # да - запрещаем присваивание и сообщаем об ошибке
                f"Ток должен быть в диапазоне 0...{self.max_current} А")
        self._check_allowed()               # хук: потомок может запретить менять ток (при аварии)
        self._current = value               # все проверки пройдены - принимаем значение

    @property
    def temperature(self):
        """Температура доступна только для чтения (сеттера нет - присвоить её снаружи нельзя)."""
        return self._temperature

    @property
    def state(self):
        """Состояние привода. В базовом классе защиты нет, поэтому всегда «НОРМА»."""
        return NORMAL

    # ---------- методы-«хуки»: потомок переопределяет их (ПОЛИМОРФИЗМ) ----------
    def _check_allowed(self):
        """Можно ли сейчас менять ток. В базовом классе - всегда можно (ничего не делаем)."""

    def _after_step(self):
        """Реакция на новую температуру после шага. В базовом классе - никакой."""

    def heat_power(self):
        """Тепловая мощность обмотки P = I^2 * R, Вт."""
        return self._current ** 2 * self.resistance

    def step(self, dt=0.1):
        """Один шаг моделирования длительностью dt секунд (метод Эйлера)."""
        # Мощность, уходящая в окружающую среду: (T - T_среды) / R_тепл
        loss = (self._temperature - self.t_ambient) / self.r_thermal
        # Изменение температуры за шаг: dT = (P_нагрева - P_отвода) / C * dt
        d_temp = (self.heat_power() - loss) / self.heat_capacity * dt
        self._temperature += d_temp         # новая температура = старая + изменение
        self._after_step()                  # даём потомку отреагировать (у ProtectedServo - проверить перегрев)

    def __str__(self):
        """Строка для print(servo) и вывода в окне."""
        return (f"{self.name}: I={self._current:.2f} А, "
                f"T={self._temperature:.1f} °C, состояние: {self.state}")


class ProtectedServo(Servo):
    """Потомок Servo: добавляет тепловую защиту (аварийный останов при перегреве)."""

    def __init__(self, name, t_trip=80.0, t_reset=60.0, **kwargs):
        self.t_trip = t_trip      # порог срабатывания защиты, °C
        self.t_reset = t_reset    # температура, ниже которой разрешён сброс аварии, °C
        # super() обращается к базовому классу: он создаст остальные поля и вызовет reset()
        super().__init__(name, **kwargs)

    def reset(self):
        """Расширяет reset() базового класса: дополнительно снимает признак аварии."""
        super().reset()           # сначала выполняем сброс базового класса (ток 0, T = T_среды)
        self._alarm = False       # затем гасим аварию

    @property
    def state(self):
        """Переопределяем свойство: теперь состояние зависит от аварии."""
        return ALARM if self._alarm else NORMAL

    @property
    def alarm(self):
        """True, если защита сработала (только чтение)."""
        return self._alarm

    def _check_allowed(self):
        """Переопределённый хук: при аварии менять ток нельзя."""
        if self._alarm:
            raise RuntimeError("Авария: ток нельзя задать до сброса защиты")

    def _after_step(self):
        """Переопределённый хук: после каждого шага проверяем перегрев."""
        # если аварии ещё нет и температура достигла порога...
        if not self._alarm and self._temperature >= self.t_trip:
            self._alarm = True        # ...фиксируем аварию
            self._current = 0.0       # ...и обесточиваем привод (аварийный останов)

    def reset_alarm(self):
        """Сброс аварии. Разрешён только после остывания привода до t_reset."""
        if not self._alarm:           # аварии нет - сбрасывать нечего
            return
        if self._temperature > self.t_reset:     # привод ещё горячий - сброс запрещён
            raise ValueError(
                f"Сброс невозможен: температура {self._temperature:.1f} °C "
                f"выше {self.t_reset} °C")
        self._alarm = False           # привод остыл - снимаем аварию


def main():
    """Проверка модели без окна: штатный режим, авария, граничные случаи."""
    dt = 0.1                          # шаг моделирования, с

    print("1. Штатный режим: ток 4.0 А, 300 с")
    servo = ProtectedServo("SERVO-1")
    servo.current = 4.0               # задаём ток через свойство (проверка диапазона внутри)
    for _ in range(int(300 / dt)):    # 3000 шагов по 0.1 с
        servo.step(dt)
    print("  ", servo)

    print("2. Перегрузка: ток 6.0 А до срабатывания защиты")
    servo = ProtectedServo("SERVO-2")
    servo.current = 6.0
    t = 0.0
    while not servo.alarm and t < 600:   # считаем, пока защита не сработает
        servo.step(dt)
        t += dt
    print(f"   защита сработала через {t:.1f} с")
    print("  ", servo)

    print("3. Сброс аварии сразу после срабатывания (привод горячий)")
    try:
        servo.reset_alarm()
    except ValueError as err:         # ловим отказ модели, программа не падает
        print("   ошибка:", err)

    print("4. Попытка задать ток во время аварии")
    try:
        servo.current = 2.0
    except RuntimeError as err:
        print("   ошибка:", err)

    print("5. Остывание и сброс аварии")
    t = 0.0
    while servo.temperature > servo.t_reset:   # ток 0, привод остывает
        servo.step(dt)
        t += dt
    servo.reset_alarm()
    print(f"   сброс выполнен через {t:.1f} с после останова")
    print("  ", servo)

    print("6. Недопустимые значения тока")
    for bad in (-0.1, 6.5):
        try:
            servo.current = bad
        except ValueError as err:
            print(f"   I = {bad}: {err}")

    print("7. Полиморфизм: одинаковый step(), разное поведение, ток 6.0 А")
    for obj in (Servo("БЕЗ ЗАЩИТЫ"), ProtectedServo("С ЗАЩИТОЙ")):
        obj.current = 6.0
        for _ in range(int(120 / dt)):
            obj.step(dt)
        print("  ", obj)


# main() запускается только при прямом запуске файла, при импорте в окно - нет
if __name__ == "__main__":
    main()
