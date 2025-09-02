import gc
import os
import json
from adafruit_clue import clue
from math import sqrt
import random
import ulab.numpy as np
from time import sleep, monotonic
from displayio import Group, Palette
from terminalio import FONT
from board import I2C, DISPLAY
from adafruit_display_text import bitmap_label as label
from adafruit_lsm6ds.lsm6ds33 import LSM6DS33
from adafruit_lsm6ds import AccelRange, Rate, AccelHPF
from vectorio import Polygon as p

# gesture A 10 samples take 6.848kb
# gesture B 10 samples take 8.192kb
# gesture C 10 samples take 4.176kb
# total is 19.216kb

i2c = I2C()
sensor = LSM6DS33(i2c)
sensor.accelerometer_range = AccelRange.RANGE_4G
sensor.high_pass_filter = AccelHPF.HPF_DIV9
sensor.accelerometer_data_rate = Rate.RATE_26_HZ

MENU = 0
TEST_SCREEN = 1
SAMPLE_MENU = 2
TAKE_SAMPLE = 3
CONFIRM_GESTURE = 4
CONFIRM_SAVE = 5
CONFIRM_LOAD = 6
CONFIRM_RESET = 7
MESSAGE_SCREEN = 8

MESSAGE_TYPE_GESTURE = "gesture"
MESSAGE_TYPE_SAVELOADRESET = "saveLoadReset"
GESTURE_A = "A"
GESTURE_B = "B"
GESTURE_C = "C"
GESTURE_CUSTOM = "Custom"
QUERY_GESTURE = "Query"

class DisplayManager:

    def __init__(self) -> None:
        self.display = DISPLAY
        self.current_screen = None
        self.current_group = None

        self.paletteR = Palette(1)
        self.paletteR[0] = 0xE00C0C # red

        self.paletteG = Palette(1)
        self.paletteG[0] = 0x0CE00C # green

        self.paletteB = Palette(1)
        self.paletteB[0] = 0xAEC6CF # blue

    def getCurrentScreen(self):
        return self.current_screen

    def setCurrentScreen(self, screen):
        self.current_screen = screen

    def getCurrentGroup(self):
        return self.current_group

    def updateDisplayGroup(self, group):
        self.current_group = group

    def clearScreen(self):
        self.display.root_group = None
        gc.collect()

    def showScreen(self, screen: int, gesture_selected="", sample_count=0, message_classify="", message="", message_confirm_type=""): 
        # Go to main menu
        if screen == MENU:
            self.clearScreen()
            self.updateDisplayGroup(self.mainMenu())
        # If current screen already test screen, just update display objects, otherwise create and load new display objects
        elif screen == TEST_SCREEN:
            if self.getCurrentScreen() == TEST_SCREEN:
                self.updateClassifyScreen(self.getCurrentGroup(), message_classify)
            else:
                self.clearScreen()
                self.updateDisplayGroup(self.classifyGesture(message_classify))
        # Go to sample menu to select which gesture to sample
        elif screen == SAMPLE_MENU:
            self.clearScreen()
            self.updateDisplayGroup(self.sampleMenu())
        # Go to screen to take sample displaying gesture selected and sample number
        elif screen == TAKE_SAMPLE:
            self.clearScreen()
            self.updateDisplayGroup(self.startSampling(gesture_selected, sample_count))
        # Screen to confirm or redo new sample taken
        elif screen == CONFIRM_GESTURE or screen == CONFIRM_SAVE or screen == CONFIRM_LOAD or screen == CONFIRM_RESET:
            self.clearScreen()
            self.updateDisplayGroup(self.confirmScreen(message_confirm_type))
        # Screen to confirm or go back from saving, loading or resetting sample data
        elif screen == MESSAGE_SCREEN:
            self.clearScreen()
            self.updateDisplayGroup(self.messageScreen(message))
        else:
            self.updateDisplayGroup(self.mainMenu())
            print("Invalid screen!")
        self.setCurrentScreen(screen)


    """
    ================================================================================================================================
    MAIN MENU SCREEN
    ================================================================================================================================
    """
    def mainMenu(self):
        label_title = label.Label(FONT, text="Main Menu", scale=2, color=0xFFFF00, y=20)
        label_title.x = (239 // 2) - ((2 * label_title.bounding_box[2]) // 2)

        triangle_test = p(points=[(10,150),(60,180),(60,120)], pixel_shader=self.paletteB)
        triangle_sample = p(points=[(230,150),(180,180),(180,120)], pixel_shader=self.paletteB)

        label_test = label.Label(FONT, text="Test", scale=2, x=10, y=100)
        label_sample = label.Label(FONT, text="Sample", scale=2, x=165, y=100)
        # Point to buttons
        #triangle_sample = Triangle(230, 150, 180, 180, 180, 120, fill=0xFFFFFF)
        #triangle_test = Triangle(10, 150, 60, 180, 60, 120, fill=0xFFFFFF)

        label_touch = label.Label(FONT, text="Touch options for sample data", scale=1, y=210)
        label_touch.x = (239 // 2) - ((label_touch.bounding_box[2]) // 2)
        label_save = label.Label(FONT, text="#0: Save", scale=1, x=10, y=230)
        label_load = label.Label(FONT, text="#1: Load", scale=1, y=230)
        label_load.x = (239 // 2) - (label_load.bounding_box[2] // 2)
        label_reset = label.Label(FONT, text="#2: Reset", scale=1, x=180, y=230)

        # Create a group to hold the label and rectangle
        group = Group()
        group.append(label_title)
        group.append(label_sample)
        group.append(label_test)
        group.append(triangle_test)
        group.append(triangle_sample)
        group.append(label_save)
        group.append(label_touch)
        group.append(label_load)
        group.append(label_reset)
        self.display.show(group)
        return group



    """
    ================================================================================================================================
    SAMPLE MENU SCREEN
    ================================================================================================================================
    """
    def sampleMenu(self):
        label_title = label.Label(FONT, text="Select gesture to sample", color=0xFFFF00, x=20, y=20)
        number_1 = label.Label(FONT, text="Touch #0", color=0xFFFF00, x=20, y=60)
        label_down = label.Label(FONT, text=GESTURE_A, scale=2, color=0xFF0000, x=20, y=90)
        number_2 = label.Label(FONT, text="Touch #1", color=0xFFFF00, x=99, y=60)
        label_up = label.Label(FONT, text=GESTURE_B, scale=2, color=0xFF0000, x=99, y=90)
        number_3 = label.Label(FONT, text="Touch #2", color=0xFFFF00, x=179, y=60)
        label_right = label.Label(FONT, text=GESTURE_C, scale=2, color=0xFF0000, x=179, y=90)
        number_4 = label.Label(FONT, text=GESTURE_CUSTOM, scale=2, color=0xFF0000, x=100, y=150)
        triangle_custom = p(points=[(230,150),(180,170),(180,130)], pixel_shader=self.paletteB)

        label_menu = label.Label(FONT, text="Back to Main Menu", color=0xFFFFFF, x=50, y=220)
        triangle_menu = p(points=[(10, 220),(40, 230),(40, 210)], pixel_shader=self.paletteB)

        group = Group()
        group.append(label_title)
        group.append(number_1)
        group.append(label_down)
        group.append(number_2)
        group.append(label_up)
        group.append(number_3)
        group.append(label_right)
        group.append(number_4)
        group.append(triangle_custom)
        group.append(triangle_menu)
        group.append(label_menu)
        self.display.show(group)
        return group

    """
    ================================================================================================================================
    TAKE SAMPLE SCREEN
    ================================================================================================================================
    """
    def startSampling(self, gesture_selected="", sample_number=0):
        label_title = label.Label(FONT, text="Hold B and start motion when light on \n Limited to 3 Seconds", color=0xFFFF00, y=20)
        label_title.x = (239 // 2) - (label_title.bounding_box[2] // 2)

        label_gesture_selected = label.Label(FONT, text="Motion: " + gesture_selected, scale=2, x=20, y=70)
        label_sample_number = label.Label(FONT, text="Sample No. " + str(sample_number) + "/3", scale=2, x=20, y=110)

        hold_B = label.Label(FONT, text="HOLD", scale=2, color=0xFF0000, x=120, y=160)
        triangle_hold_B = p(points=[(230,160),(180,180),(180,140)], pixel_shader=self.paletteB)

        label_back = label.Label(FONT, text="Long Press to go back", x=50, y=220)
        triangle_back = p(points=[(10, 220),(40, 230),(40, 210)], pixel_shader=self.paletteB)

        group = Group()
        group.append(label_title)
        group.append(label_gesture_selected)
        group.append(label_sample_number)
        group.append(hold_B)
        group.append(triangle_hold_B)
        group.append(label_back)
        group.append(triangle_back)
        self.display.show(group)
        return group

    """
    ================================================================================================================================
    CONFIRM SCREENS
    ================================================================================================================================
    """
    def confirmScreen(self, message_type=""):
        if message_type == MESSAGE_TYPE_GESTURE:
            label_title = label.Label(FONT, text="Do you want to confirm this gesture? \n Press A to Redo \n Press B to Confirm", color=0xFFFF00, y=20)
            label_redo = label.Label(FONT, text="Redo", scale=2, x=10, y=100)
        elif message_type == MESSAGE_TYPE_SAVELOADRESET:
            label_title = label.Label(FONT, text="Do you want to confirm? \n Press A to Go Back \n Press B to Confirm", color=0xFFFF00, y=20)
            label_redo = label.Label(FONT, text="Back", scale=2, x=10, y=100)
        label_confirm = label.Label(FONT, text="Confirm", scale=2, x=155, y=100)

        triangle_redo = p(points=[(10,150),(60,180),(60,120)], pixel_shader=self.paletteR)
        triangle_confirm = p(points=[(230, 150),(180, 180),(180, 120)], pixel_shader=self.paletteG)

        group = Group()
        group.append(label_title)
        group.append(label_redo)
        group.append(label_confirm)
        group.append(triangle_redo)
        group.append(triangle_confirm)
        self.display.show(group)
        return group

    """
    ================================================================================================================================
    MESSAGE SCREEN
    ================================================================================================================================
    """
    def messageScreen(self, message):
        label_title = label.Label(FONT, text=message, scale=2, color=0xFFFF00, x=40, y=100)

        group = Group()
        group.append(label_title)
        self.display.show(group)
        return group


    """
    ================================================================================================================================
    CLASSIFY SCREEN
    ================================================================================================================================
    """
    def classifyGesture(self, message_classify):
        label_title = label.Label(FONT, text="Hold B and start motion when light on \n Limited to 3 Seconds", color=0xFFFF00, y=20)
        label_title.x = (239 // 2) - (label_title.bounding_box[2] // 2)
        label_class = label.Label(FONT, text=message_classify, scale=4, color=0xFF0000, y=90)
        label_class.x = (self.display.width // 2) - ((4 * label_class.bounding_box[2]) // 2)

        label_back = label.Label(FONT, text="Long Press to go back", x=50, y=220)
        triangle_back = p(points=[(10, 220),(40, 230),(40, 210)], pixel_shader=self.paletteB)

        group = Group()
        group.append(label_title)
        group.append(label_class)
        group.append(label_back)
        group.append(triangle_back)
        self.display.show(group)
        return group

    def updateClassifyScreen(self, group, message_classify):
        group[1].text = message_classify
        self.display.show(group)
        return group
    
class Timer():
    
    @staticmethod
    def getCurrentTime():
        return round(monotonic(), 3)
    
    @staticmethod
    def getTimeElapsed(time_started):
        return Timer.getCurrentTime() - time_started


class DataManager():

    def __init__(self) -> None:
        self.current_gesture_capture = []
        self.all_gesture_data = {GESTURE_A : [], GESTURE_B : [], GESTURE_C : [], GESTURE_CUSTOM : [], QUERY_GESTURE : []}
        self.time_started = 0
        self.gesture_selected = ""
        self.has_gesture_started = False
        self.maxtime = False

    def getTimeStarted(self):
        return self.time_started
    
    def startTime(self):
        self.time_started = Timer.getCurrentTime()
    
    def resetAllGestureData(self):
        self.all_gesture_data = {GESTURE_A : [], GESTURE_B : [], GESTURE_C : [], GESTURE_CUSTOM : [], QUERY_GESTURE : []}

    def emptyCapturedGesture(self, gesture):
        self.all_gesture_data[gesture] = []

    def resetCurrentCapture(self):
        self.current_gesture_capture = []
    
    def getConvertGesturesToLists(self):
        convertedDict = {GESTURE_A : [], GESTURE_B : [], GESTURE_C : [], GESTURE_CUSTOM : [], QUERY_GESTURE : []}
        for gesture, samples in self.all_gesture_data.items():
            for sample in samples:
                convertedDict[gesture].append([list(row) for row in sample])
        return convertedDict
        
    def loadAndConvertGestureData(self, gesture_data):
        self.resetAllGestureData()
        try:
            for gesture, samples in gesture_data.items():
                # Make sure there are only 3 samples per gesture
                if len(samples) <= 3:
                    self.all_gesture_data[gesture] = [np.array(sample) for sample in samples]
                else:
                    return False
            return True
        except:
            return False

    def getCurrentCapture(self):
        return self.current_gesture_capture

    def getAllCapturedData(self):
        return self.all_gesture_data

    def getGestureCapture(self, gesture):
        if self.all_gesture_data[gesture]:
            if gesture == QUERY_GESTURE:
                return self.all_gesture_data[gesture][0]
            else:
                return self.all_gesture_data[gesture]
        else:
            return None

    def addToGestureClass(self, gesture_selected, capture_array):
        self.all_gesture_data[gesture_selected].append(capture_array)

    def getGestureSelected(self):
        return self.gesture_selected

    def setGestureSelected(self, gesture):
        self.gesture_selected = gesture

    def getSampleCount(self, gesture):
        return len(self.all_gesture_data[gesture])

    def getGestureStarted(self):
        return self.has_gesture_started

    def setGestureStarted(self, boolean):
        self.has_gesture_started = boolean

    def startGesture(self):
        while clue.button_b:
            if not self.getGestureStarted():
                sleep(0.075)
                clue.white_leds = True
                self.startTime()
                self.setGestureStarted(True)
            if Timer.getTimeElapsed(self.getTimeStarted()) < 2:
                #print(sensor.acceleration)
                #elapsed_time = self.getTimeElapsed()
                self.current_gesture_capture.append(sensor.acceleration)
                sleep(0.05)
            else:
                clue.white_leds = False
                return False

    def stopGesture(self):
        self.setGestureStarted(False)
        clue.white_leds = False

class DTW():

    # Applies itakura parallelogram constraint to DTW
    @classmethod
    def itakuraWindow(cls, i, j, new_size, sample_size, slope):
        """Giorgino, T. (2009). Computing and Visualizing Dynamic Time Warping Alignments in R: The dtw Package.
        Journal of Statistical Software, 31(7), 1–24. https://doi.org/10.18637/jss.v031.i07"""
        n = new_size
        m = sample_size

        continue_dtw = (j < slope * i) and \
                        (i <= slope * j)
        return continue_dtw

    @classmethod
    def sakoeChibaWindow(cls, i, j, new_size, sample_size, norm_mconstraint):
        """https://www.ibm.com/docs/en/informix-servers/14.10?topic=guide-advanced-analytics"""
        n = new_size
        m = sample_size

        continue_dtw = abs(i - j) < norm_mconstraint * min(n, m)

        return continue_dtw

    @staticmethod
    def euclideanD(new, sample):
        return sqrt((new[0] - sample[0])**2 + (new[1] - sample[1])**2 + (new[2] - sample[2])**2)

    @classmethod
    def dtw(cls, new, sample, global_constraint='sakoeChiba', normalised=False, norm_m=1, slope=20):
        n = len(new)
        m = len(sample)

        cost_matrix = np.zeros((n+1, m+1))

        for i in range(n+1):
            for j in range(m+1):
                cost_matrix[i, j] = float('inf')

        cost_matrix[0, 0] = 0


        for i in range(1, n+1):
            for j in range(1, m+1):
                if global_constraint == 'sakoeChiba':
                    if cls.sakoeChibaWindow(i, j, n, m, norm_m):
                        cost = cls.euclideanD(new[i-1], sample[j-1])
                        cost_matrix[i, j] = cost + min(cost_matrix[i-1, j],   # Insertion
                                                       cost_matrix[i, j-1],   # Deletion
                                                       cost_matrix[i-1, j-1]) # Match
                elif global_constraint == 'itakura':
                    if cls.itakuraWindow(i, j, n, m, slope):
                        cost = cls.euclideanD(new[i-1], sample[j-1])
                        cost_matrix[i, j] = cost + min(cost_matrix[i-1, j],   # Insertion
                                                       cost_matrix[i, j-1],   # Deletion
                                                       cost_matrix[i-1, j-1]) # Match
                elif global_constraint == 'none':
                    cost = cls.euclideanD(new[i-1], sample[j-1])
                    cost_matrix[i, j] = cost + min(cost_matrix[i-1, j],   # Insertion
                                                    cost_matrix[i, j-1],   # Deletion
                                                    cost_matrix[i-1, j-1]) # Match

        cost_distance = cost_matrix[n, m]
        cost_matrix = None
        gc.collect()

        if not normalised:
            return cost_distance
        else:
            return cost_distance / (n + m)


class kNN():

    def __init__(self) -> None:
        self.distances = []
        self.votes = {GESTURE_A: 0, GESTURE_B: 0, GESTURE_C: 0, GESTURE_CUSTOM: 0}

    def classify(self, query_gesture, all_gestures, global_constraint='sakoeChiba', norm_m=1, slope=20, k=3, normalised=True):

        # Reset distances
        self.distances = []

        # Reset votes
        self.votes = dict.fromkeys(self.votes, 0)

        if all(all_gestures[sample] == [] for sample in all_gestures if sample != QUERY_GESTURE):
            return None

        gc.collect()
        for gesture_type in all_gestures:
            if all_gestures[gesture_type]:
                for sample in all_gestures[gesture_type]:
                    if gesture_type != QUERY_GESTURE:
                        distance = DTW.dtw(query_gesture, sample, global_constraint=global_constraint, norm_m=norm_m, slope=slope, normalised=normalised)
                        if distance is None:
                            raise ValueError("Check dtw arguments!")
                        self.distances.append((gesture_type, distance))

        self.distances.sort(key = lambda x: x[1])
        neighbours = self.distances[:k]
        for neighbour in neighbours:
            self.votes[neighbour[0]] += 1

        predicted_gesture_class = max(self.votes, key=self.votes.get)
        if self.distances[0][1] > 4:
            return 'Unknown \n Gesture'

        return predicted_gesture_class
    
    def performTest(self, results, count_correct, gesture_type, query, samples, global_constraint, k, slope=20, norm_m=1):
        for i in range(5):
            time_started = Timer.getCurrentTime()
            predicted_gesture_class = self.classify(query, samples, global_constraint=global_constraint, slope=slope, norm_m=norm_m, k=k)
            time_taken = Timer.getTimeElapsed(time_started)
            results['time_taken'].append(time_taken)
            if gesture_type == predicted_gesture_class:
                count_correct += 1
        results['accuracy'] = 100 * (count_correct / 5)
        return results
        
    
    def configTest(self, gesture_type, query, samples, k, method, config):
        results = {'accuracy': 0, 'time_taken': []}
        count_correct = 0
        if method == 'itakura':
            if config['slope'] == 1.5:
                results = self.performTest(results=results, count_correct=count_correct, gesture_type=gesture_type, query=query, samples=samples, global_constraint=method, slope=1.5, k=k)
        elif method == 'sakoeChiba':
            if config['norm_m'] == 0.5:
                results = self.performTest(results=results, count_correct=count_correct, gesture_type=gesture_type, query=query, samples=samples, global_constraint=method, norm_m=0.5, k=k)
        elif method == 'normal':
            results = self.performTest(results=results, count_correct=count_correct, gesture_type=gesture_type, query=query, samples=samples, global_constraint='none', k=k)
        return results
                



displayMGR = DisplayManager()
displayMGR.showScreen(MENU)
dataMGR = DataManager()
knn = kNN()
bpressed_before = False
apressed_before = False
bool_time_started = False
plot_started = False
finish_plot = False
timer = 0


print("A <<< Press left to test   Press right to sample >>> B")
while True:

    #while not finish_plot:
    #    if not plot_started:
    #        print("Plotting")
    #        timer = Timer.getCurrentTime()
    #        plot_started = True
    #    if Timer.getTimeElapsed(timer) < 5:
    #        print(sensor.acceleration)
    #        sleep(0.05)
    #    else:
    #        finish_plot = True

    #print("Acceleration (m/s^2): x={:.2f}, y={:.2f}, z={:.2f}".format(*sensor.acceleration))

    """
    ================================================================================================================================
    MAIN MENU SCREEN
    ================================================================================================================================
    """
    if displayMGR.getCurrentScreen() == MENU:
        if clue.button_b and not bpressed_before:
            displayMGR.showScreen(SAMPLE_MENU)
            bpressed_before = True
        elif not clue.button_b:
            bpressed_before = False
        if clue.button_a and not apressed_before:
            displayMGR.showScreen(TEST_SCREEN, message_classify="Start \n Gesture")
            dataMGR.setGestureSelected(QUERY_GESTURE)
            #clue.play_tone(9000, 1)
            sleep(0.1)
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False

        if clue.touch_0:
            displayMGR.showScreen(CONFIRM_SAVE, message_confirm_type=MESSAGE_TYPE_SAVELOADRESET)

        if clue.touch_1:
            displayMGR.showScreen(CONFIRM_LOAD, message_confirm_type=MESSAGE_TYPE_SAVELOADRESET)

        if clue.touch_2:
            displayMGR.showScreen(CONFIRM_RESET, message_confirm_type=MESSAGE_TYPE_SAVELOADRESET) 

    """
    ================================================================================================================================
    CONFIRM SAVE LOAD RESET SCREENS
    ================================================================================================================================
    """
    # SAVE SAMPLES
    if displayMGR.getCurrentScreen() == CONFIRM_SAVE:
        if clue.button_b and not bpressed_before:
            gc.collect()
            displayMGR.showScreen(MESSAGE_SCREEN, message="Saving...")
            all_gestures = dataMGR.getConvertGesturesToLists()
            if all(all_gestures[sample] == [] for sample in all_gestures if sample != QUERY_GESTURE):
                displayMGR.showScreen(MESSAGE_SCREEN, message="No samples to \n save!")
                sleep(1)
                displayMGR.showScreen(MENU)
            else:
                try:
                    with open("samples.json", "w") as f:
                        json.dump(all_gestures, f)
                    displayMGR.showScreen(MESSAGE_SCREEN, message="Samples saved!")
                    sleep(1)
                    displayMGR.showScreen(MENU)
                except:
                    displayMGR.showScreen(MESSAGE_SCREEN, message="Error saving \n samples!")
                    sleep(1)
                    displayMGR.showScreen(MENU)
            bpressed_before = True
            gc.collect()
        elif not clue.button_b:
            bpressed_before = False

        if clue.button_a and not apressed_before:
            displayMGR.showScreen(MENU)
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False

    # LOAD SAMPLES
    if displayMGR.getCurrentScreen() == CONFIRM_LOAD:
        if clue.button_b and not bpressed_before:
            gc.collect()
            try:
                with open("samples.json", "r") as f:
                    gesture_data = json.load(f)
                if dataMGR.loadAndConvertGestureData(gesture_data):
                    displayMGR.showScreen(MESSAGE_SCREEN, message="Samples loaded!")
                    sleep(1)
                    displayMGR.showScreen(MENU)
                else:
                    displayMGR.showScreen(MESSAGE_SCREEN, message="Error loading \n samples!")
                    sleep(1)
                    displayMGR.showScreen(MENU)
            except:
                displayMGR.showScreen(MESSAGE_SCREEN, message="Error loading \n samples!")
                sleep(1)
                displayMGR.showScreen(MENU)
            bpressed_before = True
            gc.collect()
        elif not clue.button_b:
            bpressed_before = False

        if clue.button_a and not apressed_before:
            displayMGR.showScreen(MENU)
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False

    # RESET SAMPLES
    if displayMGR.getCurrentScreen() == CONFIRM_RESET:
        if clue.button_b and not bpressed_before:
            gc.collect()
            dataMGR.resetAllGestureData()
            displayMGR.showScreen(MESSAGE_SCREEN, message="Samples reset!")
            sleep(0.5)
            displayMGR.showScreen(MENU)
            bpressed_before = True
            gc.collect()
        elif not clue.button_b:
            bpressed_before = False

        if clue.button_a and not apressed_before:
            displayMGR.showScreen(MENU)
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False


    """
    ================================================================================================================================
    TEST SCREEN
    ================================================================================================================================
    """
    if displayMGR.getCurrentScreen() == TEST_SCREEN:
        if clue.button_b:
            dataMGR.setGestureSelected(QUERY_GESTURE)
            dataMGR.startGesture()
        elif not clue.button_b and dataMGR.getGestureStarted():
            dataMGR.stopGesture()
            displayMGR.showScreen(CONFIRM_GESTURE, message_confirm_type=MESSAGE_TYPE_GESTURE)

        if clue.button_a and not apressed_before:
            if not bool_time_started:
                dataMGR.startTime()
                bool_time_started = True
            if Timer.getTimeElapsed(dataMGR.getTimeStarted()) > 1:
                displayMGR.showScreen(MENU)
                sleep(0.5)
                apressed_before = True
        elif not clue.button_a:
            apressed_before = False
            bool_time_started = False

    # Uncomment for testing
    
        if clue.touch_0:
            #Select random sample in each gesture class
            #Classify that sample, by comparing with every other sample except itself
            #Run this 5 times each
            #Calculate time taken, accuracy, precision, recall, f1 score
            #Test with different constraints, k values, parameters, normalised and not normalised
            #Save results in a dictionary, then save to file. 
        
            #configurations:
            #k=1
			#	                             time taken	  accuracy
            #itakura    | slope  = min{n,m} |            |              
            #itakura    | slope  = 30       |            |              
            #sakoechiba | norm_m = 1        |            |              
            #sakoechiba | norm_m = 0.5      |            |              
            #normal dtw                     |            |              
#
            #k=3
            #				                time taken	  accuracy
            #itakura    | slope  = 10       |            |              
            #itakura    | slope  = 20       |            |             
            #sakoechiba | norm_m = 1        |            |              
            #sakoechiba | norm_m = 0.5      |            |             
            #normal dtw    
            
            gc.collect()
            try:
                results = []
                displayMGR.showScreen(MESSAGE_SCREEN, message="Running Tests...")
                test_dict = {GESTURE_A : 0, GESTURE_B : 0, GESTURE_C : 0, GESTURE_CUSTOM : 0}
                configurations = {
                    'itakura': [{'slope': 1.5}],
                    'sakoeChiba': [{'norm_m': 0.5}],
                    'normal': [{}]
                }
                all_samples = dataMGR.getAllCapturedData()
                all_samples.pop(QUERY_GESTURE)
                for gesture_type in all_samples:
                    test_dict[gesture_type] = (gesture_type, random.randrange(len(all_samples[gesture_type])))
                gc.collect()
                for k in [1, 3]:
                    for method, configs in configurations.items():
                        for config in configs:
                            for gesture_type in all_samples:
                                query = all_samples[gesture_type].pop(test_dict[gesture_type][1])
                                outcome = knn.configTest(gesture_type=gesture_type, query=query, samples=all_samples, k=k, method=method, config=config)
                                results.append({
                                    'gesture': gesture_type,
                                    'method': method,
                                    'config': config,
                                    'k': k,
                                    'time_taken': outcome['time_taken'],
                                    'accuracy': outcome['accuracy']
                                })
                                all_samples[gesture_type].append(query)
                                print(results)
            except:
                displayMGR.showScreen(MESSAGE_SCREEN, message="Error running \n tests!")
                sleep(1)
                displayMGR.showScreen(MENU)
            gc.collect()
            try:
                with open("results.json", "w") as f:
                    json.dump(results, f)
                displayMGR.showScreen(MESSAGE_SCREEN, message="Results saved!")
                sleep(1)
                displayMGR.showScreen(MENU)
            except:
                displayMGR.showScreen(MESSAGE_SCREEN, message="Error saving \n results!")
                sleep(1)
                displayMGR.showScreen(MENU)
    
            
            
            

    """
    ================================================================================================================================
    SAMPLE MENU SCREEN
    ================================================================================================================================
    """
    # Menu to select which gesture class to sample
    if displayMGR.getCurrentScreen() == SAMPLE_MENU:
        if clue.button_a and not apressed_before:
            displayMGR.showScreen(MENU)
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False

        if clue.button_b and not bpressed_before:
            dataMGR.setGestureSelected(GESTURE_CUSTOM)
            displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=GESTURE_CUSTOM, sample_count=dataMGR.getSampleCount(GESTURE_CUSTOM))
            sleep(0.5)
            bpressed_before = True
        elif not clue.button_b:
            bpressed_before = False

        if clue.touch_0:
            dataMGR.setGestureSelected(GESTURE_A)
            displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=GESTURE_A, sample_count=dataMGR.getSampleCount(GESTURE_A))
            sleep(0.5)
        elif clue.touch_1:
            dataMGR.setGestureSelected(GESTURE_B)
            displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=GESTURE_B, sample_count=dataMGR.getSampleCount(GESTURE_B))
            sleep(0.5)
        elif clue.touch_2:
            dataMGR.setGestureSelected(GESTURE_C)
            displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=GESTURE_C, sample_count=dataMGR.getSampleCount(GESTURE_C))
            sleep(0.5)

    """
    ================================================================================================================================
    TAKE SAMPLE SCREEN
    ================================================================================================================================
    """
    if displayMGR.getCurrentScreen() == TAKE_SAMPLE:
        # User holds button B to start recording a sample
        if clue.button_b:
            gesture = dataMGR.getGestureSelected()
            count = dataMGR.getSampleCount(gesture)
            # Continue recording new samples if max hasn't been reached
            # Otherwise inform user all samples have been taken
            if count < 3:
                dataMGR.startGesture()
            else:
                displayMGR.showScreen(MESSAGE_SCREEN, message="Cannot record \n more samples!")
                sleep(2)
                displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=gesture, sample_count=count)
        elif not clue.button_b and dataMGR.getGestureStarted():
            dataMGR.stopGesture()
            displayMGR.showScreen(CONFIRM_GESTURE, message_confirm_type=MESSAGE_TYPE_GESTURE)

        if clue.button_a and not apressed_before:
            if not bool_time_started:
                dataMGR.startTime()
                bool_time_started = True
            if Timer.getTimeElapsed(dataMGR.getTimeStarted()) > 1:
                displayMGR.showScreen(SAMPLE_MENU)
                sleep(0.5)
                apressed_before = True
        elif not clue.button_a:
            apressed_before = False
            bool_time_started = False

    """
    ================================================================================================================================
    CONFIRM GESTURE SCREEN
    ================================================================================================================================
    """
    if displayMGR.getCurrentScreen() == CONFIRM_GESTURE:
        # Press B to confirm Capture
        if clue.button_b and not bpressed_before:
            gesture = dataMGR.getGestureSelected()
            # If new query gesture, reset previously stored query gesture
            if dataMGR.getGestureCapture(QUERY_GESTURE) is not None:
                dataMGR.emptyCapturedGesture(QUERY_GESTURE)
            # Create ulab.numpy array using sample taken
            # Add it to list of samples for that class
            capture_array = np.array(dataMGR.getCurrentCapture())
            dataMGR.addToGestureClass(gesture, capture_array)
            dataMGR.resetCurrentCapture()
            if gesture != QUERY_GESTURE:
                displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=gesture, sample_count=dataMGR.getSampleCount(gesture))

            if gesture == QUERY_GESTURE:
                # Perform dynamic time warping between query gesture and all other gestures
                # Then store the distances in the dictionary in kNN class
                # Then classify the gesture using kNN
                displayMGR.showScreen(MESSAGE_SCREEN, message="Classifying...")
                predicted_gesture_class = knn.classify(dataMGR.getGestureCapture(QUERY_GESTURE), dataMGR.getAllCapturedData(), global_constraint='none', slope=1, norm_m=1, k=1)

                if predicted_gesture_class is not None:
                    displayMGR.showScreen(TEST_SCREEN, message_classify=predicted_gesture_class)
                elif predicted_gesture_class == 'Unknown \n Gesture':
                    displayMGR.showScreen(TEST_SCREEN, message_classify="Unknown \n Gesture")
                else:
                    displayMGR.showScreen(TEST_SCREEN, message_classify="No \n Samples!")

            gc.collect()
            bpressed_before = True
            # Prevent user from accidentally start recording another sample
            sleep(0.5)
        elif not clue.button_b:
            bpressed_before = False
        # User presses A to go back to previous screen to redo Sample
        if clue.button_a and not apressed_before:
            # Remove last sample from list of samples in currently selected class
            gesture = dataMGR.getGestureSelected()
            if gesture != QUERY_GESTURE:
                count = dataMGR.getSampleCount(gesture)
                displayMGR.showScreen(TAKE_SAMPLE, gesture_selected=gesture, sample_count=count)
            else:
                displayMGR.showScreen(TEST_SCREEN, message_classify="Capture \n again")
            dataMGR.resetCurrentCapture()
            apressed_before = True
        elif not clue.button_a:
            apressed_before = False