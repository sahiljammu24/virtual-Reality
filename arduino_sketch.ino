// Define the pins for your three LEDs
const int onboardLedPin = LED_BUILTIN; // Built-in LED on Arduino
const int led2Pin = 3;
const int led3Pin = 4;

// Variables to hold the state of each LED
bool onboardLedState = LOW;
bool led2State = LOW;
bool led3State = LOW;

void setup() {
  // Start serial communication at 9600 baud rate
  Serial.begin(9600);
  
  // Initialize the LED pins as outputs
  pinMode(onboardLedPin, OUTPUT);
  pinMode(led2Pin, OUTPUT);
  pinMode(led3Pin, OUTPUT);
}

void loop() {
  // Check if there is data available to read from the serial port
  if (Serial.available() > 0) {
    // Read the incoming byte
    char command = Serial.read();

    // Check which command was received
    if (command == '1') {
      onboardLedState = !onboardLedState; // Toggle the state
      digitalWrite(onboardLedPin, onboardLedState);
      Serial.println("Toggled Onboard LED");
    } 
    else if (command == '2') {
      led2State = !led2State; // Toggle the state
      digitalWrite(led2Pin, led2State);
      Serial.println("Toggled LED 2");
    } 
    else if (command == '3') {
      led3State = !led3State; // Toggle the state
      digitalWrite(led3Pin, led3State);
      Serial.println("Toggled LED 3");
    }
  }
}
